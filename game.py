import math
import random
import sys
from dataclasses import dataclass

import pygame

pygame.init()

WIDTH, HEIGHT = 1280, 720
FPS = 60
SCREEN = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("횡스크롤 액션 데모")
CLOCK = pygame.time.Clock()

# Colors
WHITE = (245, 245, 245)
BLACK = (20, 20, 20)
RED = (220, 50, 50)
DARK_RED = (120, 20, 20)
GREEN = (40, 200, 90)
BLUE = (50, 140, 255)
YELLOW = (250, 220, 70)
GRAY = (70, 70, 70)
PURPLE = (180, 100, 220)
ORANGE = (240, 140, 40)
CYAN = (80, 230, 240)

FONT = pygame.font.SysFont("malgungothic", 28)
SMALL_FONT = pygame.font.SysFont("malgungothic", 20)
BIG_FONT = pygame.font.SysFont("malgungothic", 52)

GROUND_Y = HEIGHT - 140


def clamp(value, low, high):
    return max(low, min(high, value))


@dataclass
class DamageText:
    x: float
    y: float
    value: int
    timer: float = 0.7

    def update(self, dt):
        self.timer -= dt
        self.y -= 40 * dt

    def draw(self, surface):
        txt = SMALL_FONT.render(str(self.value), True, YELLOW)
        surface.blit(txt, (self.x, self.y))


class BloodParticle:
    def __init__(self, x, y):
        angle = random.uniform(0, math.tau)
        speed = random.uniform(120, 260)
        self.x = x
        self.y = y
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed - 140
        self.life = random.uniform(0.35, 0.8)
        self.size = random.randint(2, 5)

    def update(self, dt):
        self.life -= dt
        self.vy += 600 * dt
        self.x += self.vx * dt
        self.y += self.vy * dt

    def draw(self, surface):
        if self.life > 0:
            pygame.draw.circle(surface, RED, (int(self.x), int(self.y)), self.size)


class Player:
    def __init__(self):
        self.w = 50
        self.h = 78
        self.x = 120
        self.y = GROUND_Y - self.h
        self.vx = 0
        self.vy = 0
        self.speed = 360
        self.jump_power = -620
        self.on_ground = True

        self.max_hp = 200
        self.hp = self.max_hp
        self.invuln = 0

        self.skill1_cd = 0
        self.skill2_cd = 0
        self.ult_ready = 0
        self.ult_max = 100

        self.facing = 1
        self.airborne_timer = 0

    @property
    def rect(self):
        return pygame.Rect(int(self.x), int(self.y), self.w, self.h)

    def update(self, dt, keys):
        self.vx = 0
        if keys[pygame.K_a]:
            self.vx = -self.speed
            self.facing = -1
        if keys[pygame.K_d]:
            self.vx = self.speed
            self.facing = 1

        if self.airborne_timer > 0:
            self.airborne_timer -= dt
            self.vy += 900 * dt
        else:
            if keys[pygame.K_w] and self.on_ground:
                self.vy = self.jump_power
                self.on_ground = False
            if keys[pygame.K_s] and self.on_ground:
                self.vx *= 0.45
            self.vy += 1200 * dt

        self.x += self.vx * dt
        self.y += self.vy * dt

        if self.y + self.h >= GROUND_Y:
            self.y = GROUND_Y - self.h
            self.vy = 0
            self.on_ground = True

        self.x = clamp(self.x, 0, WIDTH - self.w)

        self.invuln = max(0, self.invuln - dt)
        self.skill1_cd = max(0, self.skill1_cd - dt)
        self.skill2_cd = max(0, self.skill2_cd - dt)

    def take_damage(self, amount):
        if self.invuln > 0:
            return False
        self.hp -= amount
        self.invuln = 0.35
        return True

    def gain_ult(self, amount):
        self.ult_ready = clamp(self.ult_ready + amount, 0, self.ult_max)

    def draw(self, surface):
        color = CYAN if self.invuln <= 0 else (140, 230, 255)
        pygame.draw.rect(surface, color, self.rect, border_radius=8)
        pygame.draw.rect(surface, BLACK, self.rect, 2, border_radius=8)


class Monster:
    def __init__(self, stage):
        self.w = 48
        self.h = 64
        self.x = random.randint(340, WIDTH - 80)
        self.y = GROUND_Y - self.h
        self.speed = random.uniform(110, 170) + stage * 14
        self.max_hp = 65 + stage * 30
        self.hp = self.max_hp
        self.hit_cd = random.uniform(0.25, 0.7)

    @property
    def rect(self):
        return pygame.Rect(int(self.x), int(self.y), self.w, self.h)

    def update(self, dt, player):
        direction = -1 if self.x > player.x else 1
        self.x += direction * self.speed * dt
        self.x = clamp(self.x, 0, WIDTH - self.w)
        self.hit_cd -= dt

    def try_attack(self, player):
        if self.hit_cd <= 0 and self.rect.colliderect(player.rect):
            self.hit_cd = random.uniform(0.6, 1.15)
            return player.take_damage(8)
        return False

    def draw(self, surface):
        pygame.draw.rect(surface, PURPLE, self.rect, border_radius=8)
        pygame.draw.rect(surface, BLACK, self.rect, 2, border_radius=8)

        # Head HP bar
        bar_w = 52
        ratio = self.hp / self.max_hp
        ox = self.x + (self.w - bar_w) / 2
        oy = self.y - 14
        pygame.draw.rect(surface, DARK_RED, (ox, oy, bar_w, 7), border_radius=4)
        pygame.draw.rect(surface, GREEN, (ox, oy, bar_w * ratio, 7), border_radius=4)


class Telegraph:
    def __init__(self, rect, duration, attack_name):
        self.rect = pygame.Rect(rect)
        self.duration = duration
        self.attack_name = attack_name

    def update(self, dt):
        self.duration -= dt

    def draw(self, surface):
        tele = pygame.Surface((self.rect.w, self.rect.h), pygame.SRCALPHA)
        tele.fill((255, 40, 40, 128))  # 50% opacity
        surface.blit(tele, self.rect.topleft)


class Boss:
    def __init__(self):
        self.name = "더미데이터의 보스 킹"
        self.w = 140
        self.h = 170
        self.x = WIDTH - 300
        self.y = GROUND_Y - self.h
        self.max_hp = 1200
        self.hp = self.max_hp
        self.cooldown = 2.0
        self.telegraphs = []
        self.pending_attack = None
        self.pending_timer = 0
        self.last_hit = 0

    @property
    def rect(self):
        return pygame.Rect(int(self.x), int(self.y), self.w, self.h)

    def update(self, dt, player, black_bombs):
        self.cooldown -= dt
        self.last_hit = max(0, self.last_hit - dt)

        for t in self.telegraphs:
            t.update(dt)
        self.telegraphs = [t for t in self.telegraphs if t.duration > 0]

        # Bomb mechanic: player collects and launches to boss
        for bomb in black_bombs[:]:
            bomb.update(dt)
            if bomb.state == "falling" and bomb.rect().colliderect(player.rect):
                bomb.state = "to_boss"
            if bomb.state == "to_boss" and bomb.rect().colliderect(self.rect):
                self.hp -= 80
                self.last_hit = 0.2
                black_bombs.remove(bomb)
            elif bomb.y > HEIGHT + 30:
                black_bombs.remove(bomb)

        if self.pending_attack:
            self.pending_timer -= dt
            if self.pending_timer <= 0:
                self.execute_attack(player)
                self.pending_attack = None
            return

        if self.cooldown <= 0:
            self.start_pattern(player)
            self.cooldown = random.uniform(1.8, 2.8)

    def start_pattern(self, player):
        pattern = random.choice(["smash", "sweep", "ground_pound"])
        if pattern == "smash":
            rect = pygame.Rect(player.x - 30, GROUND_Y - 90, 140, 90)
            rect.clamp_ip(pygame.Rect(0, 0, WIDTH, HEIGHT))
            self.telegraphs.append(Telegraph(rect, 0.65, pattern))
            self.pending_attack = pattern
            self.pending_timer = 0.65
        elif pattern == "sweep":
            offset = -220 if player.x < self.x else 0
            rect = pygame.Rect(self.x + offset, GROUND_Y - 80, 260, 80)
            rect.clamp_ip(pygame.Rect(0, 0, WIDTH, HEIGHT))
            self.telegraphs.append(Telegraph(rect, 0.75, pattern))
            self.pending_attack = pattern
            self.pending_timer = 0.75
        else:
            rect = pygame.Rect(0, GROUND_Y - 120, WIDTH, 120)
            self.telegraphs.append(Telegraph(rect, 0.9, pattern))
            self.pending_attack = pattern
            self.pending_timer = 0.9

    def execute_attack(self, player):
        if not self.telegraphs:
            return
        area = self.telegraphs[-1].rect
        if area.colliderect(player.rect):
            if self.pending_attack == "ground_pound":
                damaged = player.take_damage(22)
                if damaged:
                    player.airborne_timer = 0.45
                    player.vy = -540
            elif self.pending_attack == "smash":
                player.take_damage(18)
            elif self.pending_attack == "sweep":
                player.take_damage(14)

    def draw(self, surface):
        color = ORANGE if self.last_hit <= 0 else (255, 190, 120)
        pygame.draw.rect(surface, color, self.rect, border_radius=12)
        pygame.draw.rect(surface, BLACK, self.rect, 3, border_radius=12)
        for t in self.telegraphs:
            t.draw(surface)


class BlackBomb:
    def __init__(self):
        self.x = random.randint(120, WIDTH - 120)
        self.y = -20
        self.vy = random.uniform(180, 260)
        self.state = "falling"

    def rect(self):
        return pygame.Rect(int(self.x) - 12, int(self.y) - 12, 24, 24)

    def update(self, dt):
        if self.state == "falling":
            self.y += self.vy * dt
        elif self.state == "to_boss":
            # trajectory handled in boss update by pulling toward right side boss position
            target_x, target_y = WIDTH - 230, GROUND_Y - 100
            dx, dy = target_x - self.x, target_y - self.y
            dist = max(1, math.hypot(dx, dy))
            self.x += dx / dist * 600 * dt
            self.y += dy / dist * 600 * dt

    def draw(self, surface):
        pygame.draw.circle(surface, (25, 25, 25), (int(self.x), int(self.y)), 12)
        pygame.draw.circle(surface, (100, 100, 100), (int(self.x), int(self.y)), 12, 2)


class Game:
    def __init__(self):
        self.state = "start"
        self.stage = 1
        self.player = Player()
        self.monsters = []
        self.boss = None
        self.bombs = []
        self.blood = []
        self.damage_texts = []
        self.bomb_spawn_timer = 3.5

        self.start_stage(1)

    def start_stage(self, stage):
        self.stage = stage
        self.state = "stage"
        self.player.x, self.player.y = 120, GROUND_Y - self.player.h
        self.monsters = [Monster(stage) for _ in range(random.randint(3, 6))]

    def start_boss(self):
        self.state = "boss"
        self.player.x, self.player.y = 120, GROUND_Y - self.player.h
        self.boss = Boss()
        self.bombs = []
        self.bomb_spawn_timer = 2.8

    def process_input(self, dt):
        keys = pygame.key.get_pressed()
        self.player.update(dt, keys)

    def player_attack_rect(self, mode="skill1"):
        if mode == "skill1":
            rng = 130
            h = 70
        elif mode == "skill2":
            rng = 190
            h = 90
        else:  # ult
            rng = 320
            h = 180

        x = self.player.x + self.player.w if self.player.facing > 0 else self.player.x - rng
        y = self.player.y + self.player.h / 2 - h / 2
        return pygame.Rect(int(x), int(y), rng, h)

    def cast_skill(self, mode):
        if mode == "skill1" and self.player.skill1_cd <= 0:
            self.player.skill1_cd = 0.7
            area = self.player_attack_rect("skill1")
            self.deal_damage(area, random.randint(20, 30), ult_gain=18)
        elif mode == "skill2" and self.player.skill2_cd <= 0:
            self.player.skill2_cd = 1.8
            area = self.player_attack_rect("skill2")
            self.deal_damage(area, random.randint(38, 52), ult_gain=26)
        elif mode == "ult" and self.player.ult_ready >= self.player.ult_max:
            self.player.ult_ready = 0
            area = self.player_attack_rect("ult")
            self.deal_damage(area, random.randint(95, 120), ult_gain=0)

    def deal_damage(self, area, damage, ult_gain):
        if self.state == "stage":
            for m in self.monsters[:]:
                if area.colliderect(m.rect):
                    m.hp -= damage
                    self.damage_texts.append(DamageText(m.x, m.y - 12, damage))
                    self.player.gain_ult(ult_gain)
                    if m.hp <= 0:
                        self.spawn_blood(m.x + m.w / 2, m.y + m.h / 2)
                        self.monsters.remove(m)
        elif self.state == "boss" and self.boss and area.colliderect(self.boss.rect):
            self.boss.hp -= damage
            self.boss.last_hit = 0.18
            self.damage_texts.append(DamageText(self.boss.x + 30, self.boss.y - 10, damage))
            self.player.gain_ult(ult_gain)

    def spawn_blood(self, x, y):
        for _ in range(22):
            self.blood.append(BloodParticle(x, y))

    def update(self, dt):
        self.process_input(dt)

        if self.player.hp <= 0:
            self.__init__()
            self.state = "start"
            return

        if self.state == "stage":
            for m in self.monsters:
                m.update(dt, self.player)
                if m.try_attack(self.player):
                    self.damage_texts.append(DamageText(self.player.x, self.player.y - 16, 8))

            if not self.monsters:
                if self.stage < 3:
                    self.start_stage(self.stage + 1)
                else:
                    self.start_boss()

        elif self.state == "boss":
            self.boss.update(dt, self.player, self.bombs)
            self.bomb_spawn_timer -= dt
            if self.bomb_spawn_timer <= 0:
                self.bombs.append(BlackBomb())
                self.bomb_spawn_timer = random.uniform(2.1, 4.0)

            if self.boss.hp <= 0:
                self.state = "ending"

        for p in self.blood:
            p.update(dt)
        self.blood = [p for p in self.blood if p.life > 0]

        for d in self.damage_texts:
            d.update(dt)
        self.damage_texts = [d for d in self.damage_texts if d.timer > 0]

    def draw_background(self):
        SCREEN.fill((28, 30, 42))
        pygame.draw.rect(SCREEN, (45, 48, 66), (0, GROUND_Y, WIDTH, HEIGHT - GROUND_Y))
        pygame.draw.line(SCREEN, (80, 86, 112), (0, GROUND_Y), (WIDTH, GROUND_Y), 4)

    def draw_ui(self):
        # player HP bar + ultimate charge at bottom-left
        pygame.draw.rect(SCREEN, GRAY, (30, HEIGHT - 70, 300, 16), border_radius=8)
        hp_ratio = max(0, self.player.hp / self.player.max_hp)
        pygame.draw.rect(SCREEN, RED, (30, HEIGHT - 70, 300 * hp_ratio, 16), border_radius=8)

        pygame.draw.rect(SCREEN, GRAY, (30, HEIGHT - 42, 300, 12), border_radius=6)
        ult_ratio = self.player.ult_ready / self.player.ult_max
        pygame.draw.rect(SCREEN, BLUE, (30, HEIGHT - 42, 300 * ult_ratio, 12), border_radius=6)

        hp_txt = SMALL_FONT.render(f"HP {int(self.player.hp)} / {self.player.max_hp}", True, WHITE)
        ult_txt = SMALL_FONT.render("궁극기: T (충전 완료 시 사용)", True, WHITE)
        SCREEN.blit(hp_txt, (336, HEIGHT - 76))
        SCREEN.blit(ult_txt, (336, HEIGHT - 48))

        stage_txt = SMALL_FONT.render(f"Stage {self.stage}" if self.state != "boss" else "Boss Stage", True, WHITE)
        SCREEN.blit(stage_txt, (28, 20))

        skill_txt = SMALL_FONT.render(
            f"E 스킬1 CD:{self.player.skill1_cd:.1f}   R 스킬2 CD:{self.player.skill2_cd:.1f}",
            True,
            WHITE,
        )
        SCREEN.blit(skill_txt, (28, 46))

        if self.state == "boss" and self.boss:
            name_surface = FONT.render(self.boss.name, True, WHITE)
            name_x = WIDTH // 2 - name_surface.get_width() // 2
            SCREEN.blit(name_surface, (name_x, 18))

            # boss HP bar below name
            bw, bh = 540, 18
            bx, by = WIDTH // 2 - bw // 2, 58
            pygame.draw.rect(SCREEN, DARK_RED, (bx, by, bw, bh), border_radius=8)
            ratio = max(0, self.boss.hp / self.boss.max_hp)
            pygame.draw.rect(SCREEN, GREEN, (bx, by, bw * ratio, bh), border_radius=8)
            pygame.draw.rect(SCREEN, BLACK, (bx, by, bw, bh), 2, border_radius=8)

    def draw(self):
        self.draw_background()

        if self.state == "start":
            title = BIG_FONT.render("횡스크롤 액션 데모", True, WHITE)
            info1 = FONT.render("WASD 이동 / E,R 스킬 / T 궁극기", True, WHITE)
            info2 = FONT.render("ENTER 를 눌러 게임 시작", True, YELLOW)
            SCREEN.blit(title, (WIDTH // 2 - title.get_width() // 2, 220))
            SCREEN.blit(info1, (WIDTH // 2 - info1.get_width() // 2, 330))
            SCREEN.blit(info2, (WIDTH // 2 - info2.get_width() // 2, 390))

        elif self.state in ("stage", "boss"):
            self.player.draw(SCREEN)

            for m in self.monsters:
                m.draw(SCREEN)

            if self.state == "boss" and self.boss:
                self.boss.draw(SCREEN)
                for bomb in self.bombs:
                    bomb.draw(SCREEN)

            for p in self.blood:
                p.draw(SCREEN)

            for d in self.damage_texts:
                d.draw(SCREEN)

            self.draw_ui()

        elif self.state == "ending":
            msg1 = BIG_FONT.render("보스를 처치했습니다!", True, YELLOW)
            msg2 = FONT.render("엔딩 씬: 영웅은 새로운 해골을 주웠다...", True, WHITE)
            msg3 = FONT.render("ESC 종료 / ENTER 다시 시작", True, WHITE)
            SCREEN.blit(msg1, (WIDTH // 2 - msg1.get_width() // 2, 250))
            SCREEN.blit(msg2, (WIDTH // 2 - msg2.get_width() // 2, 335))
            SCREEN.blit(msg3, (WIDTH // 2 - msg3.get_width() // 2, 390))

        pygame.display.flip()


def main():
    game = Game()

    running = True
    while running:
        dt = CLOCK.tick(FPS) / 1000

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False

                if game.state == "start" and event.key == pygame.K_RETURN:
                    game = Game()
                    game.state = "stage"
                elif game.state == "ending" and event.key == pygame.K_RETURN:
                    game = Game()
                    game.state = "stage"

                if game.state in ("stage", "boss"):
                    if event.key == pygame.K_e:
                        game.cast_skill("skill1")
                    elif event.key == pygame.K_r:
                        game.cast_skill("skill2")
                    elif event.key == pygame.K_t:
                        game.cast_skill("ult")

        if game.state in ("stage", "boss"):
            game.update(dt)

        game.draw()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
