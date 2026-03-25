"""
DOOM 스타일(레이캐스팅) 1인칭 슈터 데모
실행: python doom_like.py
필요: pip install pygame
"""

import math
import random
import sys
from dataclasses import dataclass

import pygame

# ----------------------- 기본 설정 -----------------------
WIDTH, HEIGHT = 1280, 720
HALF_H = HEIGHT // 2
FPS = 60
FOV = math.pi / 3  # 60도
HALF_FOV = FOV / 2
NUM_RAYS = 320
MAX_DEPTH = 20
DELTA_ANGLE = FOV / NUM_RAYS
SCALE = WIDTH // NUM_RAYS

PLAYER_SPEED = 3.0
PLAYER_ROT_SPEED = 2.2
PLAYER_SIZE = 0.18

MAP_STR = [
    "################",
    "#......#.......#",
    "#..##..#..##...#",
    "#......#.......#",
    "#..#........#..#",
    "#..#..##....#..#",
    "#......#....#..#",
    "#..##..#....#..#",
    "#......####.#..#",
    "#...............#",
    "#..######.......#",
    "#..........##...#",
    "#..#............#",
    "#..#......#######",
    "#...............#",
    "#################",
]

WORLD_MAP = set()
for y, row in enumerate(MAP_STR):
    for x, c in enumerate(row):
        if c == "#":
            WORLD_MAP.add((x, y))

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("DOOM-like Raycasting Demo")
clock = pygame.time.Clock()
font = pygame.font.SysFont("consolas", 24)
big_font = pygame.font.SysFont("consolas", 56)


@dataclass
class Enemy:
    x: float
    y: float
    hp: int = 40
    speed: float = 1.0
    alive: bool = True

    def dist_to(self, px, py):
        return math.hypot(self.x - px, self.y - py)

    def update(self, dt, player_x, player_y):
        if not self.alive:
            return
        dx, dy = player_x - self.x, player_y - self.y
        dist = math.hypot(dx, dy)
        if dist < 0.01:
            return

        # 플레이어 쪽으로 이동하되, 벽과 충돌하면 정지
        if dist > 1.4:
            nx, ny = dx / dist, dy / dist
            test_x = self.x + nx * self.speed * dt
            test_y = self.y + ny * self.speed * dt
            if (int(test_x), int(self.y)) not in WORLD_MAP:
                self.x = test_x
            if (int(self.x), int(test_y)) not in WORLD_MAP:
                self.y = test_y


class Game:
    def __init__(self):
        self.player_x = 2.5
        self.player_y = 2.5
        self.angle = 0.0
        self.hp = 100
        self.ammo = 80
        self.state = "play"  # play, win, dead
        self.shot_flash = 0.0
        self.damage_cool = 0.0

        # 적 랜덤 배치
        self.enemies = []
        self.spawn_enemies(12)

    def spawn_enemies(self, count):
        candidates = []
        for y in range(len(MAP_STR)):
            for x in range(len(MAP_STR[0])):
                if (x, y) not in WORLD_MAP:
                    if math.hypot(x + 0.5 - self.player_x, y + 0.5 - self.player_y) > 5:
                        candidates.append((x + 0.5, y + 0.5))
        random.shuffle(candidates)
        for i in range(min(count, len(candidates))):
            ex, ey = candidates[i]
            self.enemies.append(Enemy(ex, ey, hp=random.randint(30, 55), speed=random.uniform(0.6, 1.4)))

    def wall_collision(self, x, y):
        return (int(x), int(y)) in WORLD_MAP

    def handle_input(self, dt):
        keys = pygame.key.get_pressed()

        sin_a = math.sin(self.angle)
        cos_a = math.cos(self.angle)

        dx = dy = 0.0
        step = PLAYER_SPEED * dt

        if keys[pygame.K_w]:
            dx += cos_a * step
            dy += sin_a * step
        if keys[pygame.K_s]:
            dx -= cos_a * step
            dy -= sin_a * step
        if keys[pygame.K_a]:
            dx += sin_a * step
            dy -= cos_a * step
        if keys[pygame.K_d]:
            dx -= sin_a * step
            dy += cos_a * step

        if keys[pygame.K_LEFT]:
            self.angle -= PLAYER_ROT_SPEED * dt
        if keys[pygame.K_RIGHT]:
            self.angle += PLAYER_ROT_SPEED * dt

        nx = self.player_x + dx
        ny = self.player_y + dy

        if not self.wall_collision(nx + PLAYER_SIZE if dx > 0 else nx - PLAYER_SIZE, self.player_y):
            self.player_x = nx
        if not self.wall_collision(self.player_x, ny + PLAYER_SIZE if dy > 0 else ny - PLAYER_SIZE):
            self.player_y = ny

    def cast_rays(self):
        rays = []
        cur_angle = self.angle - HALF_FOV

        for _ in range(NUM_RAYS):
            sin_a = math.sin(cur_angle)
            cos_a = math.cos(cur_angle)

            depth = 0.0
            hit = False
            while depth < MAX_DEPTH and not hit:
                depth += 0.02
                x = self.player_x + cos_a * depth
                y = self.player_y + sin_a * depth
                if (int(x), int(y)) in WORLD_MAP:
                    hit = True

            # 어안 보정
            depth *= math.cos(self.angle - cur_angle)
            depth = max(depth, 0.0001)

            proj_h = min(int(900 / depth), HEIGHT)
            shade = 255 / (1 + depth * depth * 0.18)
            rays.append((depth, proj_h, shade))
            cur_angle += DELTA_ANGLE

        return rays

    def shoot(self):
        if self.state != "play":
            return
        if self.ammo <= 0:
            return

        self.ammo -= 1
        self.shot_flash = 0.08

        # 중앙 조준선 기준으로 가장 가까운 적에게 판정
        best_enemy = None
        best_dist = 1e9

        for e in self.enemies:
            if not e.alive:
                continue
            dx, dy = e.x - self.player_x, e.y - self.player_y
            dist = math.hypot(dx, dy)
            target_angle = math.atan2(dy, dx)

            diff = (target_angle - self.angle + math.pi) % (2 * math.pi) - math.pi
            if abs(diff) < 0.08:  # 조준선 각도 허용치
                # 벽 가림 체크
                blocked = self.raycast_blocked(target_angle, dist)
                if not blocked and dist < best_dist:
                    best_dist = dist
                    best_enemy = e

        if best_enemy:
            dmg = random.randint(18, 32)
            best_enemy.hp -= dmg
            if best_enemy.hp <= 0:
                best_enemy.alive = False

    def raycast_blocked(self, angle, max_dist):
        sin_a = math.sin(angle)
        cos_a = math.cos(angle)
        depth = 0.0
        while depth < max_dist:
            depth += 0.03
            x = self.player_x + cos_a * depth
            y = self.player_y + sin_a * depth
            if (int(x), int(y)) in WORLD_MAP:
                return True
        return False

    def update_enemies(self, dt):
        alive_count = 0
        for e in self.enemies:
            if e.alive:
                alive_count += 1
                e.update(dt, self.player_x, self.player_y)
                if e.dist_to(self.player_x, self.player_y) < 0.85 and self.damage_cool <= 0:
                    self.hp -= random.randint(5, 9)
                    self.damage_cool = 0.7

        if alive_count == 0:
            self.state = "win"
        if self.hp <= 0:
            self.state = "dead"

    def update(self, dt):
        if self.state == "play":
            self.handle_input(dt)
            self.update_enemies(dt)

        self.shot_flash = max(0.0, self.shot_flash - dt)
        self.damage_cool = max(0.0, self.damage_cool - dt)

    def draw_world(self):
        # 하늘 / 바닥
        screen.fill((20, 20, 28))
        pygame.draw.rect(screen, (35, 35, 35), (0, HALF_H, WIDTH, HALF_H))

        rays = self.cast_rays()
        z_buffer = []

        # 벽 렌더
        for i, (depth, proj_h, shade) in enumerate(rays):
            c = int(shade)
            color = (c, c // 2, c // 3)
            x = i * SCALE
            y = HALF_H - proj_h // 2
            pygame.draw.rect(screen, color, (x, y, SCALE + 1, proj_h))
            z_buffer.append(depth)

        # 적 스프라이트 렌더(간단 원형)
        for e in self.enemies:
            if not e.alive:
                continue
            dx, dy = e.x - self.player_x, e.y - self.player_y
            dist = math.hypot(dx, dy)
            angle_to_enemy = math.atan2(dy, dx)
            diff = (angle_to_enemy - self.angle + math.pi) % (2 * math.pi) - math.pi

            if -HALF_FOV < diff < HALF_FOV and dist > 0.2:
                screen_x = int((diff + HALF_FOV) / FOV * WIDTH)
                size = int(min(380 / dist, 220))
                y = HALF_H - size // 2

                ray_idx = int(screen_x / SCALE)
                if 0 <= ray_idx < len(z_buffer) and dist < z_buffer[ray_idx] + 0.2:
                    # 거리 따라 색
                    shade = max(70, 255 - int(dist * 28))
                    color = (shade, 40, 40)
                    pygame.draw.circle(screen, color, (screen_x, y + size // 2), size // 2)
                    # 적 체력 작은 바
                    hp_ratio = max(0, e.hp / 55)
                    pygame.draw.rect(screen, (60, 20, 20), (screen_x - 24, y - 10, 48, 6))
                    pygame.draw.rect(screen, (220, 30, 30), (screen_x - 24, y - 10, int(48 * hp_ratio), 6))

    def draw_weapon_and_ui(self):
        # 조준선
        pygame.draw.line(screen, (255, 255, 255), (WIDTH // 2 - 10, HALF_H), (WIDTH // 2 + 10, HALF_H), 2)
        pygame.draw.line(screen, (255, 255, 255), (WIDTH // 2, HALF_H - 10), (WIDTH // 2, HALF_H + 10), 2)

        # 총(하단 중앙)
        gun_w, gun_h = 230, 130
        gun_x = WIDTH // 2 - gun_w // 2
        gun_y = HEIGHT - gun_h + (8 if self.shot_flash > 0 else 0)
        pygame.draw.rect(screen, (90, 90, 95), (gun_x, gun_y, gun_w, gun_h), border_radius=16)
        pygame.draw.rect(screen, (50, 50, 56), (gun_x + 40, gun_y + 28, 150, 34), border_radius=12)

        if self.shot_flash > 0:
            pygame.draw.circle(screen, (255, 230, 120), (WIDTH // 2, gun_y - 6), 18)

        # UI
        alive = sum(1 for e in self.enemies if e.alive)
        hud = f"HP {self.hp:3d}   AMMO {self.ammo:3d}   ENEMIES {alive:2d}"
        txt = font.render(hud, True, (230, 230, 230))
        screen.blit(txt, (22, 20))

        help_txt = font.render("WASD 이동 / ←→ 회전 / 마우스좌클릭 또는 SPACE 사격 / R 재시작", True, (210, 210, 210))
        screen.blit(help_txt, (22, HEIGHT - 36))

    def draw_state_overlay(self):
        if self.state == "win":
            t1 = big_font.render("YOU WIN", True, (255, 230, 80))
            t2 = font.render("R 키로 다시 시작", True, (255, 255, 255))
            screen.blit(t1, (WIDTH // 2 - t1.get_width() // 2, 260))
            screen.blit(t2, (WIDTH // 2 - t2.get_width() // 2, 340))
        elif self.state == "dead":
            t1 = big_font.render("YOU DIED", True, (255, 80, 80))
            t2 = font.render("R 키로 다시 시작", True, (255, 255, 255))
            screen.blit(t1, (WIDTH // 2 - t1.get_width() // 2, 260))
            screen.blit(t2, (WIDTH // 2 - t2.get_width() // 2, 340))

    def draw_minimap(self):
        # 좌상단 미니맵 (디버그 겸 플레이 보조)
        scale = 10
        ox, oy = 18, 60
        for y, row in enumerate(MAP_STR):
            for x, _ in enumerate(row):
                color = (40, 40, 40)
                if (x, y) in WORLD_MAP:
                    color = (95, 95, 95)
                pygame.draw.rect(screen, color, (ox + x * scale, oy + y * scale, scale - 1, scale - 1))

        for e in self.enemies:
            if e.alive:
                ex = ox + int(e.x * scale)
                ey = oy + int(e.y * scale)
                pygame.draw.circle(screen, (220, 60, 60), (ex, ey), 3)

        px = ox + int(self.player_x * scale)
        py = oy + int(self.player_y * scale)
        pygame.draw.circle(screen, (80, 200, 255), (px, py), 4)
        lx = px + int(math.cos(self.angle) * 8)
        ly = py + int(math.sin(self.angle) * 8)
        pygame.draw.line(screen, (80, 200, 255), (px, py), (lx, ly), 2)

    def draw(self):
        self.draw_world()
        self.draw_weapon_and_ui()
        self.draw_minimap()
        self.draw_state_overlay()
        pygame.display.flip()


def main():
    game = Game()

    running = True
    while running:
        dt = clock.tick(FPS) / 1_000

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_r:
                    game = Game()
                elif event.key == pygame.K_SPACE:
                    game.shoot()
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    game.shoot()

        game.update(dt)
        game.draw()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
