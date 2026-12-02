import sys
import math
import random
import json
import os
import pygame
from arcade_profile import ArcadeProfile, ArcadeScreen, window_presets

# Inicialização
pygame.init()
pygame.joystick.init()
profile = ArcadeProfile()
presenter = ArcadeScreen()

# --- CRIAÇÃO AUTOMÁTICA DE PASTAS ---
SKINS_DIR = "Skins"
MUSICAS_DIR = "musicas"

os.makedirs(SKINS_DIR, exist_ok=True)
os.makedirs(MUSICAS_DIR, exist_ok=True)

# --- CONFIGURAÇÃO DAS TELAS E RESOLUÇÕES ---
VIEW_W = 1920
VIEW_H = 1000  # Altura de cada tela (Total Interno = 2000px)
TOTAL_H = VIEW_H * 2

RESOLUTIONS = window_presets(pygame, (VIEW_W, TOTAL_H))
curr_res_idx = 0
is_fullscreen = False

screen = pygame.display.set_mode(RESOLUTIONS[curr_res_idx], pygame.RESIZABLE)
pygame.display.set_caption("STELLAR SOULS: DUAL VOID - Official DS Arcade v10.0")

surf_top = pygame.Surface((VIEW_W, VIEW_H))
surf_bottom = pygame.Surface((VIEW_W, VIEW_H))
full_canvas = pygame.Surface((VIEW_W, TOTAL_H))

# Configurações de Rotação e Troca de Telas
swap_screens = False    # True = Projetor Embaixo / Notebook Em Cima
rotation_angle = 0      # 0, 90, 180, 270 graus

# --- CARREGAMENTO DA FONTE CUSTOMIZADA ---
FONT_FILENAME = "DeterminationMonoWebRegular-Z5oq.ttf"

def get_font(size):
    if os.path.exists(FONT_FILENAME):
        try:
            return pygame.font.Font(FONT_FILENAME, size)
        except Exception as e:
            print(f"Erro ao carregar fonte {FONT_FILENAME}: {e}")
    return pygame.font.SysFont("Arial", size, bold=True)

font = get_font(24)
font_large = get_font(37)
font_title = get_font(57)

# --- ARQUIVO DE PLACAR (HIGH SCORES - TOP 5) ---
HIGHSCORE_FILE = "highscores.json"

def load_highscores():
    default_hs = {
        "solo": [{"name": "---", "score": 0, "round": 1} for _ in range(5)],
        "coop": [{"name": "---", "score": 0, "round": 1} for _ in range(5)]
    }
    if os.path.exists(HIGHSCORE_FILE):
        try:
            with open(HIGHSCORE_FILE, "r") as f:
                data = json.load(f)
                # Conversao retrocompativel caso existisse recorde unico antigo
                if isinstance(data.get("solo"), dict): data["solo"] = [data["solo"]]
                if isinstance(data.get("coop"), dict): data["coop"] = [data["coop"]]

                while len(data.setdefault("solo", [])) < 5:
                    data["solo"].append({"name": "---", "score": 0, "round": 1})
                while len(data.setdefault("coop", [])) < 5:
                    data["coop"].append({"name": "---", "score": 0, "round": 1})
                return data
        except Exception:
            pass
    return default_hs

def save_highscores(hs_data):
    try:
        with open(HIGHSCORE_FILE, "w") as f:
            json.dump(hs_data, f, indent=4)
    except Exception:
        pass

highscores = profile.records if profile.sdk else load_highscores()

# --- SISTEMA DE ÁUDIO ---
current_bgm_prefix = None

def find_audio_file(prefix):
    if os.path.exists(MUSICAS_DIR):
        valid_exts = ('.mp3', '.wav', '.ogg', '.flac')
        for f in os.listdir(MUSICAS_DIR):
            name, ext = os.path.splitext(f)
            if name.lower() == prefix.lower() and ext.lower() in valid_exts:
                return os.path.join(MUSICAS_DIR, f)
    return None

def play_bgm(prefix):
    global current_bgm_prefix
    if not pygame.mixer.get_init() or current_bgm_prefix == prefix:
        return
    audio_path = find_audio_file(prefix)
    if audio_path:
        try:
            pygame.mixer.music.load(audio_path)
            pygame.mixer.music.set_volume(float(os.environ.get('HUB_MUSIC_VOLUME', '0.55')))
            pygame.mixer.music.play(-1)
            current_bgm_prefix = prefix
        except Exception as e:
            print(f"Erro ao carregar BGM {prefix}: {e}")
    else:
        pygame.mixer.music.stop()
        current_bgm_prefix = prefix

def generate_synth_sound(freq=440, duration=0.08, vol=0.06):
    sample_rate = 22050
    n_samples = int(sample_rate * duration)
    buf = bytearray()
    for i in range(n_samples):
        t = i / sample_rate
        val = int(127 + 127 * math.sin(2 * math.pi * freq * t))
        buf.append(val)
    try:
        sound = pygame.mixer.Sound(buffer=bytes(buf))
        sound.set_volume(vol)
        return sound
    except Exception:
        return None

sfx_shoot_file = find_audio_file("tiro")
sfx_hit_file = find_audio_file("acerto")
sfx_menu_file = find_audio_file("menu")

sfx_shoot = pygame.mixer.Sound(sfx_shoot_file) if sfx_shoot_file and pygame.mixer.get_init() else generate_synth_sound(550, 0.06, 0.06)
sfx_hit = pygame.mixer.Sound(sfx_hit_file) if sfx_hit_file and pygame.mixer.get_init() else generate_synth_sound(220, 0.08, 0.08)
sfx_menu = pygame.mixer.Sound(sfx_menu_file) if sfx_menu_file and pygame.mixer.get_init() else generate_synth_sound(800, 0.04, 0.06)

if sfx_shoot: sfx_shoot.set_volume(0.06)
if sfx_hit: sfx_hit.set_volume(0.08)
if sfx_menu: sfx_menu.set_volume(0.06)

def play_sfx(sfx_obj):
    if sfx_obj:
        try:
            sfx_obj.play()
        except Exception:
            pass

# --- SKINS E GIFS ANIMADOS ---
def get_skin_files():
    skins = ["DEFAULT_HEART"]
    if os.path.exists(SKINS_DIR):
        valid_exts = (".png", ".jpg", ".jpeg", ".bmp", ".webp", ".gif")
        files = [f for f in os.listdir(SKINS_DIR) if f.lower().endswith(valid_exts)]
        
        def sort_key(filename):
            name, _ = os.path.splitext(filename)
            return (0, int(name)) if name.isdigit() else (1, name)

        files.sort(key=sort_key)
        for f in files:
            skins.append(os.path.join(SKINS_DIR, f))
    return skins

def load_and_scale_skin(skin_path, target_size=(28, 28)):
    if skin_path == "DEFAULT_HEART":
        return None

    frames = []
    if skin_path.lower().endswith(".gif"):
        try:
            from PIL import Image, ImageSequence
            pil_img = Image.open(skin_path)
            for frame in ImageSequence.Iterator(pil_img):
                frame_rgba = frame.convert("RGBA")
                raw_str = frame_rgba.tobytes()
                pg_img = pygame.image.fromstring(raw_str, frame_rgba.size, "RGBA")
                w, h = pg_img.get_size()
                if w > target_size[0] or h > target_size[1]:
                    scaled = pygame.transform.smoothscale(pg_img, target_size)
                else:
                    scaled = pygame.transform.scale(pg_img, target_size)
                frames.append(scaled)
        except Exception:
            pass

    if not frames:
        try:
            img = pygame.image.load(skin_path).convert_alpha()
            w, h = img.get_size()
            if w > target_size[0] or h > target_size[1]:
                scaled = pygame.transform.smoothscale(img, target_size)
            else:
                scaled = pygame.transform.scale(img, target_size)
            frames.append(scaled)
        except Exception as e:
            print(f"Erro ao carregar skin {skin_path}: {e}")
            return None

    return frames

COLOR_PALETTE = [
    ("Vermelho", (255, 40, 40)),
    ("Azul", (40, 180, 255)),
    ("Verde", (40, 255, 100)),
    ("Amarelo", (255, 220, 0)),
    ("Magenta", (220, 50, 255)),
    ("Ciano", (0, 255, 255)),
    ("Laranja", (255, 140, 0)),
    ("Branco", (255, 255, 255))
]

BOSS_PALETTES = [
    ((200, 30, 60), (255, 100, 0)),
    ((140, 30, 220), (0, 220, 255)),
    ((220, 200, 30), (255, 255, 255)),
    ((30, 220, 100), (200, 255, 50)),
    ((255, 50, 180), (100, 255, 255)),
    ((80, 80, 255), (180, 220, 255)),
    ((255, 80, 0), (255, 220, 0))
]

BOSS_TITLES = [
    "DREADNOUGHT PRIME", "VOID TITAN", "ASTRAL NEMESIS", "NEBULA OVERLORD",
    "CYBER BEHEMOTH", "HYPERION ZERO", "DARK MATTER KING", "COSMIC ENTITY"
]

# --- ESTADOS DO JOGO ---
STATE_MENU = 0
STATE_CUSTOMIZE = 1
STATE_PLAYING = 2
STATE_PAUSED = 3
STATE_GAMEOVER = 4

game_state = STATE_MENU
is_coop_mode = False

cust_player = 1
cust_step = 0
cust_color_idx = 0
cust_skin_idx = 0
active_text_input = ""

round_num = 1
max_hp = 100

stars = [{"x": random.randint(0, VIEW_W), "y": random.randint(0, TOTAL_H), "s": random.randint(1, 3)} for _ in range(120)]

p1 = {
    "name": "P1", "x": VIEW_W // 2 - 120, "y": 1500, "hp": 100, "score": 0,
    "speed": 7, "speed_timer": 0, "radius": 14, "shoot_cooldown": 0, "invulnerable": 0,
    "color": (255, 40, 40), "skin_path": "DEFAULT_HEART", "skin_frames": None,
    "triple_timer": 0, "shield": False
}

p2 = {
    "name": "P2", "x": VIEW_W // 2 + 120, "y": 1500, "hp": 100, "score": 0,
    "speed": 7, "speed_timer": 0, "radius": 14, "shoot_cooldown": 0, "invulnerable": 0,
    "color": (40, 180, 255), "skin_path": "DEFAULT_HEART", "skin_frames": None,
    "triple_timer": 0, "shield": False
}

player_bullets = []
enemy_bullets = []
explosions = []
powerups = []
enemies = []

boss = {
    "active": False, "name": "BOSS", "patterns": [0, 1, 2],
    "color_primary": (200, 30, 60), "color_secondary": (255, 100, 0),
    "x": VIEW_W // 2, "y": 200, "hp": 1000, "max_hp": 1000,
    "dir": 1, "speed": 4, "timer": 0
}

joysticks = []
def update_joysticks():
    global joysticks
    joysticks = [pygame.joystick.Joystick(i) for i in range(pygame.joystick.get_count())]
    for j in joysticks:
        j.init()

update_joysticks()

def spawn_invaders():
    global enemies
    enemies.clear()
    rows, cols = 4, 10
    start_x, start_y = (VIEW_W - (cols * 120)) // 2, 120

    hp_normal = 1 + (round_num - 1) // 2
    hp_special = 2 + (round_num - 1)

    for r in range(rows):
        for c in range(cols):
            e_type = "special" if r == 0 else "normal"
            enemies.append({
                "x": start_x + c * 120, "y": start_y + r * 70,
                "type": e_type,
                "hp": hp_special if e_type == "special" else hp_normal,
                "dir": 1, "width": 60, "height": 40
            })

def party():
    return [p1, p2] if is_coop_mode else [p1]


def record_stage(*, checkpoint=False, finished=False):
    profile.record(is_coop_mode, round_num, party(), checkpoint=checkpoint, finished=finished)


def start_new_game():
    global round_num, game_state, player_bullets, enemy_bullets, powerups, explosions
    round_num = 1

    p1["hp"] = max_hp; p1["score"] = 0; p1["x"] = VIEW_W // 2 - (120 if is_coop_mode else 0)
    p1["y"] = 1500; p1["invulnerable"] = 0; p1["triple_timer"] = 0; p1["speed_timer"] = 0; p1["shield"] = False

    p2["hp"] = max_hp if is_coop_mode else 0; p2["score"] = 0
    p2["x"] = VIEW_W // 2 + 120; p2["y"] = 1500; p2["invulnerable"] = 0
    p2["triple_timer"] = 0; p2["speed_timer"] = 0; p2["shield"] = False

    player_bullets.clear()
    enemy_bullets.clear()
    explosions.clear()
    powerups.clear()
    boss["active"] = False
    round_num = profile.resume(is_coop_mode, party())
    if profile.sdk:
        p1["name"] = profile.name
    spawn_invaders()
    game_state = STATE_PLAYING
    record_stage(checkpoint=True)

# --- ATUALIZAÇÃO DO PLACAR TOP 5 ---
def check_and_update_highscores():
    if profile.sdk:
        record_stage(finished=True)
        return
    if is_coop_mode:
        total_score = p1["score"] + p2["score"]
        rec_name = f"{p1['name']} & {p2['name']}"
        mode_key = "coop"
    else:
        total_score = p1["score"]
        rec_name = p1["name"]
        mode_key = "solo"

    scores_list = highscores.get(mode_key, [])
    scores_list.append({
        "name": rec_name,
        "score": total_score,
        "round": round_num
    })
    
    # Ordena decrescente pela pontuação e mantem o TOP 5
    scores_list.sort(key=lambda x: x["score"], reverse=True)
    highscores[mode_key] = scores_list[:5]
    save_highscores(highscores)

def spawn_powerup(x, y):
    if random.random() < 0.28:
        p_type = random.choice(["HEAL", "TRIPLE", "SHIELD", "SPEED"])
        powerups.append({"x": x, "y": y, "vy": 3, "type": p_type})

def spawn_explosion(x, y, color):
    explosions.append({
        "x": x, "y": y, "color": color,
        "radius": 3, "max_radius": 20, "life": 12
    })
    play_sfx(sfx_hit)

clock = pygame.time.Clock()

available_skins = get_skin_files()
running = True
while running:
    dt = clock.tick(60)

    if game_state in (STATE_MENU, STATE_CUSTOMIZE):
        play_bgm("inicio")
    elif game_state == STATE_PLAYING:
        play_bgm("game")
    elif game_state == STATE_PAUSED:
        play_bgm("pause")

    # 1. PROCESSAMENTO DE EVENTOS
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            if game_state in (STATE_PLAYING, STATE_PAUSED):
                record_stage()
            running = False
            break

        elif event.type in (pygame.JOYDEVICEADDED, pygame.JOYDEVICEREMOVED):
            update_joysticks()

        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_F1:
                swap_screens = not swap_screens
                play_sfx(sfx_menu)

            elif event.key == pygame.K_F2:
                rotation_angle = (rotation_angle + 90) % 360
                play_sfx(sfx_menu)

            elif event.key == pygame.K_F3:
                curr_res_idx = (curr_res_idx + 1) % len(RESOLUTIONS)
                if not is_fullscreen:
                    screen = pygame.display.set_mode(RESOLUTIONS[curr_res_idx], pygame.RESIZABLE)
                play_sfx(sfx_menu)

            elif event.key == pygame.K_F11:
                is_fullscreen = not is_fullscreen
                if is_fullscreen:
                    screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
                else:
                    screen = pygame.display.set_mode(RESOLUTIONS[curr_res_idx], pygame.RESIZABLE)
                play_sfx(sfx_menu)

            elif game_state == STATE_MENU and event.key in (pygame.K_1, pygame.K_KP1, pygame.K_2, pygame.K_KP2):
                is_coop_mode = event.key in (pygame.K_2, pygame.K_KP2)
                cust_player, cust_step, cust_color_idx, cust_skin_idx = 1, 0, 0, 0
                active_text_input = ""
                game_state = STATE_CUSTOMIZE
                play_sfx(sfx_menu)

            elif game_state == STATE_CUSTOMIZE:
                p_ref = p1 if cust_player == 1 else p2

                if cust_step == 0:
                    if event.key in (pygame.K_LEFT, pygame.K_a):
                        cust_color_idx = (cust_color_idx - 1) % len(COLOR_PALETTE)
                        play_sfx(sfx_menu)
                    elif event.key in (pygame.K_RIGHT, pygame.K_d):
                        cust_color_idx = (cust_color_idx + 1) % len(COLOR_PALETTE)
                        play_sfx(sfx_menu)
                    elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                        p_ref["color"] = COLOR_PALETTE[cust_color_idx][1]
                        cust_step = 1
                        play_sfx(sfx_menu)

                elif cust_step == 1:
                    if event.key in (pygame.K_LEFT, pygame.K_a):
                        cust_skin_idx = (cust_skin_idx - 1) % len(available_skins)
                        play_sfx(sfx_menu)
                    elif event.key in (pygame.K_RIGHT, pygame.K_d):
                        cust_skin_idx = (cust_skin_idx + 1) % len(available_skins)
                        play_sfx(sfx_menu)
                    elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                        selected_skin = available_skins[cust_skin_idx]
                        p_ref["skin_path"] = selected_skin
                        p_ref["skin_frames"] = load_and_scale_skin(selected_skin)
                        if profile.sdk and cust_player == 1:
                            if is_coop_mode:
                                cust_player, cust_step, cust_color_idx, cust_skin_idx = 2, 0, 1, 0
                            else:
                                start_new_game()
                        else:
                            cust_step = 2
                        active_text_input = ""
                        play_sfx(sfx_menu)

                elif cust_step == 2:
                    if event.key == pygame.K_RETURN:
                        p_ref["name"] = active_text_input.strip() if active_text_input.strip() else f"P{cust_player}"
                        play_sfx(sfx_menu)
                        if cust_player == 1 and is_coop_mode:
                            cust_player = 2
                            cust_step = 0
                            cust_color_idx = 1
                            cust_skin_idx = 0
                            active_text_input = ""
                        else:
                            start_new_game()
                    elif event.key == pygame.K_BACKSPACE:
                        active_text_input = active_text_input[:-1]
                    else:
                        if len(active_text_input) < 10 and event.unicode.isalnum():
                            active_text_input += event.unicode.upper()

            elif event.key in (pygame.K_p, pygame.K_ESCAPE):
                if game_state == STATE_PLAYING:
                    game_state = STATE_PAUSED
                    record_stage()
                elif game_state == STATE_PAUSED: game_state = STATE_PLAYING
                play_sfx(sfx_menu)

            elif event.key in (pygame.K_r, pygame.K_SPACE, pygame.K_RETURN):
                if game_state in (STATE_GAMEOVER, STATE_PAUSED):
                    game_state = STATE_MENU
                    play_sfx(sfx_menu)

        elif event.type == pygame.JOYBUTTONDOWN:
            if event.button == 7:
                if game_state == STATE_PLAYING:
                    game_state = STATE_PAUSED
                    record_stage()
                elif game_state == STATE_PAUSED: game_state = STATE_PLAYING
                elif game_state == STATE_GAMEOVER: game_state = STATE_MENU
                play_sfx(sfx_menu)
            elif event.button == 0 and game_state == STATE_GAMEOVER:
                game_state = STATE_MENU
                play_sfx(sfx_menu)

    if not running:
        break

    # 2. MOVER ESTRELAS
    for st in stars:
        st["y"] += st["s"]
        if st["y"] > TOTAL_H:
            st["y"] = 0; st["x"] = random.randint(0, VIEW_W)

    # 3. LÓGICA DO JOGO
    if game_state == STATE_PLAYING:
        keys = pygame.key.get_pressed()

        # --- CONTROLES P1 ---
        if p1["hp"] > 0:
            dx1, dy1 = 0, 0
            if keys[pygame.K_a]: dx1 -= 1
            if keys[pygame.K_d]: dx1 += 1
            if keys[pygame.K_w]: dy1 -= 1
            if keys[pygame.K_s]: dy1 += 1
            shoot1 = keys[pygame.K_SPACE] or keys[pygame.K_z]

            if len(joysticks) >= 1:
                j1 = joysticks[0]
                ax0, ax1 = j1.get_axis(0), j1.get_axis(1)
                if abs(ax0) > 0.2: dx1 = ax0
                if abs(ax1) > 0.2: dy1 = ax1
                if j1.get_button(0) or j1.get_axis(5) > 0.3: shoot1 = True

            norm1 = math.hypot(dx1, dy1)
            eff_speed1 = p1["speed"] + (4.5 if p1["speed_timer"] > 0 else 0)
            if norm1 > 0:
                p1["x"] += (dx1 / norm1) * eff_speed1
                p1["y"] += (dy1 / norm1) * eff_speed1

            p1["x"] = max(100, min(VIEW_W - 100, p1["x"]))
            p1["y"] = max(VIEW_H + 60, min(TOTAL_H - 120, p1["y"]))

            if p1["shoot_cooldown"] > 0: p1["shoot_cooldown"] -= 1
            if p1["triple_timer"] > 0: p1["triple_timer"] -= 1
            if p1["speed_timer"] > 0: p1["speed_timer"] -= 1

            if shoot1 and p1["shoot_cooldown"] == 0:
                play_sfx(sfx_shoot)
                if p1["triple_timer"] > 0:
                    player_bullets.append({"x": p1["x"], "y": p1["y"] - 15, "vx": -3, "vy": -16, "color": p1["color"], "owner": 1})
                    player_bullets.append({"x": p1["x"], "y": p1["y"] - 15, "vx": 0, "vy": -16, "color": p1["color"], "owner": 1})
                    player_bullets.append({"x": p1["x"], "y": p1["y"] - 15, "vx": 3, "vy": -16, "color": p1["color"], "owner": 1})
                else:
                    player_bullets.append({"x": p1["x"], "y": p1["y"] - 15, "vx": 0, "vy": -16, "color": p1["color"], "owner": 1})
                p1["shoot_cooldown"] = 8

            if p1["invulnerable"] > 0: p1["invulnerable"] -= 1

        # --- CONTROLES P2 ---
        if is_coop_mode and p2["hp"] > 0:
            dx2, dy2 = 0, 0
            if keys[pygame.K_LEFT]: dx2 -= 1
            if keys[pygame.K_RIGHT]: dx2 += 1
            if keys[pygame.K_UP]: dy2 -= 1
            if keys[pygame.K_DOWN]: dy2 += 1
            shoot2 = keys[pygame.K_RETURN] or keys[pygame.K_RSHIFT]

            if len(joysticks) >= 2:
                j2 = joysticks[1]
                ax0, ax1 = j2.get_axis(0), j2.get_axis(1)
                if abs(ax0) > 0.2: dx2 = ax0
                if abs(ax1) > 0.2: dy2 = ax1
                if j2.get_button(0) or j2.get_axis(5) > 0.3: shoot2 = True

            norm2 = math.hypot(dx2, dy2)
            eff_speed2 = p2["speed"] + (4.5 if p2["speed_timer"] > 0 else 0)
            if norm2 > 0:
                p2["x"] += (dx2 / norm2) * eff_speed2
                p2["y"] += (dy2 / norm2) * eff_speed2

            p2["x"] = max(100, min(VIEW_W - 100, p2["x"]))
            p2["y"] = max(VIEW_H + 60, min(TOTAL_H - 120, p2["y"]))

            if p2["shoot_cooldown"] > 0: p2["shoot_cooldown"] -= 1
            if p2["triple_timer"] > 0: p2["triple_timer"] -= 1
            if p2["speed_timer"] > 0: p2["speed_timer"] -= 1

            if shoot2 and p2["shoot_cooldown"] == 0:
                play_sfx(sfx_shoot)
                if p2["triple_timer"] > 0:
                    player_bullets.append({"x": p2["x"], "y": p2["y"] - 15, "vx": -3, "vy": -16, "color": p2["color"], "owner": 2})
                    player_bullets.append({"x": p2["x"], "y": p2["y"] - 15, "vx": 0, "vy": -16, "color": p2["color"], "owner": 2})
                    player_bullets.append({"x": p2["x"], "y": p2["y"] - 15, "vx": 3, "vy": -16, "color": p2["color"], "owner": 2})
                else:
                    player_bullets.append({"x": p2["x"], "y": p2["y"] - 15, "vx": 0, "vy": -16, "color": p2["color"], "owner": 2})
                p2["shoot_cooldown"] = 8

            if p2["invulnerable"] > 0: p2["invulnerable"] -= 1

        if p1["hp"] <= 0 and (not is_coop_mode or p2["hp"] <= 0):
            check_and_update_highscores()
            game_state = STATE_GAMEOVER

        for pb in player_bullets[:]:
            pb["x"] += pb.get("vx", 0)
            pb["y"] += pb["vy"]
            if pb["y"] < 0 or pb["x"] < 0 or pb["x"] > VIEW_W:
                player_bullets.remove(pb)

        for exp in explosions[:]:
            exp["life"] -= 1
            exp["radius"] += 1.2
            if exp["life"] <= 0:
                explosions.remove(exp)

        for pw in powerups[:]:
            pw["y"] += pw["vy"]
            if pw["y"] > TOTAL_H:
                powerups.remove(pw); continue

            for p_curr in (p1, p2):
                if p_curr["hp"] > 0:
                    if math.hypot(pw["x"] - p_curr["x"], pw["y"] - p_curr["y"]) < 30:
                        if pw["type"] == "HEAL": p_curr["hp"] = min(max_hp, p_curr["hp"] + 25)
                        elif pw["type"] == "TRIPLE": p_curr["triple_timer"] = 360
                        elif pw["type"] == "SPEED": p_curr["speed_timer"] = 360
                        elif pw["type"] == "SHIELD": p_curr["shield"] = True
                        powerups.remove(pw); break

        # Invasores
        if not boss["active"]:
            move_down = False
            e_speed = 2.5 + (round_num * 0.4)
            for e in enemies:
                e["x"] += e["dir"] * e_speed
                if e["x"] < 80 or e["x"] > VIEW_W - 120: move_down = True

                fire_chance = 0.006 + (round_num * 0.002)
                if not is_coop_mode: fire_chance *= 0.6

                if random.random() < fire_chance:
                    if e["type"] == "normal":
                        enemy_bullets.append({"x": e["x"] + 30, "y": e["y"] + 40, "vx": 0, "vy": 6 + round_num * 0.5, "color": (0, 220, 255), "r": 5})
                    elif e["type"] == "special":
                        for angle in (-0.3, 0, 0.3):
                            enemy_bullets.append({
                                "x": e["x"] + 30, "y": e["y"] + 40,
                                "vx": math.sin(angle) * (6 + round_num * 0.3), "vy": math.cos(angle) * (6 + round_num * 0.3),
                                "color": (255, 100, 255), "r": 6
                            })

            if move_down:
                for e in enemies:
                    e["dir"] *= -1; e["y"] += 25

            if len(enemies) == 0:
                boss["active"] = True
                boss["name"] = random.choice(BOSS_TITLES)
                boss["patterns"] = random.sample(range(10), 3)
                palette = random.choice(BOSS_PALETTES)
                boss["color_primary"] = palette[0]
                boss["color_secondary"] = palette[1]
                boss["max_hp"] = (600 if not is_coop_mode else 1000) + (round_num - 1) * 250
                boss["hp"] = boss["max_hp"]
                boss["timer"] = 0

        # Boss
        else:
            boss["x"] += boss["dir"] * (boss["speed"] + round_num * 0.3)
            if boss["x"] < 250 or boss["x"] > VIEW_W - 250: boss["dir"] *= -1

            boss["timer"] += 1
            current_pattern_idx = (boss["timer"] // 180) % 3
            pattern_id = boss["patterns"][current_pattern_idx]

            if pattern_id == 0:
                fire_rate = max(10, 25 - round_num * 2)
                if boss["timer"] % fire_rate == 0:
                    num_b = 14 + round_num * 2
                    for i in range(num_b):
                        ang = (i / num_b) * math.pi * 2 + (boss["timer"] * 0.1)
                        enemy_bullets.append({"x": boss["x"], "y": boss["y"] + 50, "vx": math.cos(ang) * 6, "vy": math.sin(ang) * 6, "color": boss["color_secondary"], "r": 7})

            elif pattern_id == 1:
                if boss["timer"] % max(8, 14 - round_num) == 0:
                    targets = [p for p in (p1, p2) if p["hp"] > 0]
                    target = random.choice(targets) if targets else p1
                    p_dx, p_dy = target["x"] - boss["x"], target["y"] - boss["y"]
                    dist = math.hypot(p_dx, p_dy)
                    if dist > 0:
                        enemy_bullets.append({"x": boss["x"], "y": boss["y"] + 50, "vx": (p_dx / dist) * 8.5, "vy": (p_dy / dist) * 8.5, "color": (255, 220, 0), "r": 6})

            elif pattern_id == 2:
                if boss["timer"] % 15 == 0:
                    side_x = 100 if random.random() < 0.5 else VIEW_W - 100
                    vx_dir = 5 if side_x == 100 else -5
                    enemy_bullets.append({"x": side_x, "y": random.randint(100, 600), "vx": vx_dir, "vy": random.uniform(3, 6), "color": (50, 255, 150), "r": 8})

            elif pattern_id == 3:
                if boss["timer"] % 20 == 0:
                    for i in range(12):
                        ang = (i / 12) * math.pi * 2
                        enemy_bullets.append({"x": boss["x"], "y": boss["y"] + 50, "vx": math.cos(ang) * 7, "vy": math.sin(ang) * 7, "color": boss["color_primary"], "r": 8})

            elif pattern_id == 4:
                if boss["timer"] % 15 == 0:
                    for spread in (-4, -2, 0, 2, 4):
                        enemy_bullets.append({"x": boss["x"], "y": boss["y"] + 50, "vx": spread, "vy": 7.5, "color": boss["color_secondary"], "r": 7})

            elif pattern_id == 5:
                if boss["timer"] % 10 == 0:
                    rx = random.randint(200, VIEW_W - 200)
                    enemy_bullets.append({"x": rx, "y": 100, "vx": 0, "vy": 9, "color": (255, 100, 200), "r": 7})

            elif pattern_id == 6:
                if boss["timer"] % 12 == 0:
                    t_off = boss["timer"] * 0.15
                    enemy_bullets.append({"x": boss["x"] - 50, "y": boss["y"] + 50, "vx": math.sin(t_off) * 5, "vy": 7, "color": (0, 255, 200), "r": 7})
                    enemy_bullets.append({"x": boss["x"] + 50, "y": boss["y"] + 50, "vx": -math.sin(t_off) * 5, "vy": 7, "color": (0, 255, 200), "r": 7})

            elif pattern_id == 7:
                if boss["timer"] % 16 == 0:
                    enemy_bullets.append({"x": 120, "y": 80, "vx": 4.5, "vy": 6, "color": (255, 50, 50), "r": 8})
                    enemy_bullets.append({"x": VIEW_W - 120, "y": 80, "vx": -4.5, "vy": 6, "color": (255, 50, 50), "r": 8})

            elif pattern_id == 8:
                if boss["timer"] % 25 == 0:
                    gap = random.randint(0, 15)
                    for i in range(16):
                        if i != gap and i != (gap + 1) % 16:
                            ang = (i / 16) * math.pi * 2
                            enemy_bullets.append({"x": boss["x"], "y": boss["y"] + 50, "vx": math.cos(ang) * 6.5, "vy": math.sin(ang) * 6.5, "color": (255, 215, 0), "r": 7})

            elif pattern_id == 9:
                if boss["timer"] % 8 == 0:
                    vx_val = math.cos(boss["timer"] * 0.2) * 6
                    enemy_bullets.append({"x": boss["x"], "y": boss["y"] + 50, "vx": vx_val, "vy": 8, "color": (150, 255, 50), "r": 6})

        for eb in enemy_bullets[:]:
            eb["x"] += eb["vx"]; eb["y"] += eb["vy"]

            if eb["y"] > TOTAL_H + 20 or eb["x"] < -20 or eb["x"] > VIEW_W + 20:
                enemy_bullets.remove(eb); continue

            for p_curr in (p1, p2):
                if p_curr["hp"] > 0 and p_curr["invulnerable"] == 0:
                    if math.hypot(eb["x"] - p_curr["x"], eb["y"] - p_curr["y"]) < (p_curr["radius"] + eb["r"]):
                        if p_curr["shield"]: p_curr["shield"] = False
                        else: p_curr["hp"] = max(0, p_curr["hp"] - 15)
                        p_curr["invulnerable"] = 40
                        enemy_bullets.remove(eb); break

        # Colisão Tiros x Inimigos
        for pb in player_bullets[:]:
            p_rect = pygame.Rect(pb["x"] - 3, pb["y"] - 10, 6, 20)
            hit_enemy = False

            for e in enemies[:]:
                e_rect = pygame.Rect(e["x"], e["y"], e["width"], e["height"])
                if p_rect.colliderect(e_rect):
                    e["hp"] -= 1
                    pts = 20 if e["type"] == "special" else 10
                    if pb["owner"] == 1: p1["score"] += pts
                    else: p2["score"] += pts

                    spawn_explosion(pb["x"], pb["y"], pb["color"])

                    if e["hp"] <= 0:
                        spawn_powerup(e["x"] + 30, e["y"] + 20)
                        enemies.remove(e)
                    hit_enemy = True; break

            if hit_enemy:
                player_bullets.remove(pb); continue

            if boss["active"]:
                b_rect = pygame.Rect(boss["x"] - 120, boss["y"] - 40, 240, 80)
                if p_rect.colliderect(b_rect):
                    boss["hp"] -= 5
                    if pb["owner"] == 1: p1["score"] += 5
                    else: p2["score"] += 5

                    spawn_explosion(pb["x"], pb["y"], pb["color"])
                    player_bullets.remove(pb)

                    if boss["hp"] <= 0:
                        if pb["owner"] == 1: p1["score"] += 1000
                        else: p2["score"] += 1000

                        boss["active"] = False
                        round_num += 1
                        spawn_powerup(boss["x"], boss["y"])

                        for p_curr in (p1, p2):
                            if is_coop_mode or p_curr == p1:
                                if p_curr["hp"] <= 0:
                                    p_curr["hp"] = 50
                                    p_curr["invulnerable"] = 90
                                else:
                                    p_curr["hp"] = min(max_hp, p_curr["hp"] + 50)

                        spawn_invaders()
                        record_stage(checkpoint=True)

    # =========================================================================
    # --- RENDERIZAÇÃO: TELA DE CIMA (PROJETOR) ---
    # =========================================================================
    surf_top.fill((5, 5, 12))

    for st in stars:
        if st["y"] < VIEW_H:
            pygame.draw.circle(surf_top, (200, 200, 255), (st["x"], st["y"]), st["s"])

    if game_state in (STATE_PLAYING, STATE_PAUSED, STATE_GAMEOVER):
        for e in enemies:
            color = (255, 80, 180) if e["type"] == "special" else (0, 230, 120)
            pygame.draw.rect(surf_top, color, (e["x"], e["y"], e["width"], e["height"]), border_radius=8)

        if boss["active"]:
            pygame.draw.ellipse(surf_top, boss["color_primary"], (boss["x"] - 130, boss["y"] - 45, 260, 90))
            pygame.draw.ellipse(surf_top, boss["color_secondary"], (boss["x"] - 80, boss["y"] - 25, 160, 50))

            pygame.draw.rect(surf_top, (50, 50, 50), (VIEW_W // 2 - 400, 30, 800, 25))
            boss_hp_w = int(800 * (boss["hp"] / boss["max_hp"]))
            pygame.draw.rect(surf_top, (255, 40, 40), (VIEW_W // 2 - 400, 30, boss_hp_w, 25))
            txt_bname = font.render(f"[ BOSS: {boss['name']} ]", True, (255, 255, 255))
            surf_top.blit(txt_bname, (VIEW_W // 2 - (txt_bname.get_width() // 2), 60))

        for pb in player_bullets:
            if pb["y"] < VIEW_H:
                pygame.draw.rect(surf_top, pb["color"], (pb["x"] - 3, pb["y"], 6, 18))

        for eb in enemy_bullets:
            if eb["y"] < VIEW_H:
                pygame.draw.circle(surf_top, eb["color"], (int(eb["x"]), int(eb["y"])), eb["r"])

        for exp in explosions:
            if exp["y"] < VIEW_H:
                pygame.draw.circle(surf_top, exp["color"], (int(exp["x"]), int(exp["y"])), int(exp["radius"]), width=2)

        t_round = font_large.render(f"ROUND {round_num}", True, (255, 255, 255))
        surf_top.blit(t_round, (VIEW_W // 2 - 60, 20))
        t_s1 = font.render(f"{p1['name']}: {p1['score']} PTS", True, p1["color"])
        surf_top.blit(t_s1, (30, 20))

        if is_coop_mode:
            t_s2 = font.render(f"{p2['name']}: {p2['score']} PTS", True, p2["color"])
            surf_top.blit(t_s2, (VIEW_W - 250, 20))

    elif game_state in (STATE_MENU, STATE_CUSTOMIZE):
        t_title = font_title.render("STELLAR SOULS: DUAL VOID", True, (0, 255, 150))
        surf_top.blit(t_title, (VIEW_W // 2 - 330, VIEW_H // 2 - 50))
        t_sub = font_large.render("[ TELA DO PROJETOR CONFIGURADA ]", True, (200, 200, 200))
        surf_top.blit(t_sub, (VIEW_W // 2 - 280, VIEW_H // 2 + 30))

    # =========================================================================
    # --- RENDERIZAÇÃO: TELA DE BAIXO (NOTEBOOK) ---
    # =========================================================================
    surf_bottom.fill((0, 0, 0))

    for st in stars:
        if st["y"] >= VIEW_H:
            pygame.draw.circle(surf_bottom, (150, 150, 200), (st["x"], st["y"] - VIEW_H), st["s"])

    if game_state in (STATE_PLAYING, STATE_PAUSED):
        if boss["active"]:
            bx = int(boss["x"])
            pygame.draw.polygon(surf_bottom, (255, 40, 40), [(bx - 15, 5), (bx + 15, 5), (bx, 22)])
        else:
            for e in enemies:
                ex = int(e["x"] + e["width"] // 2)
                color = (255, 80, 180) if e["type"] == "special" else (0, 230, 120)
                pygame.draw.rect(surf_bottom, color, (ex - 4, 8, 8, 10))

    box_rect = pygame.Rect(80, 40, VIEW_W - 160, VIEW_H - 140)
    pygame.draw.rect(surf_bottom, (255, 255, 255), box_rect, width=6)

    if game_state in (STATE_PLAYING, STATE_PAUSED, STATE_GAMEOVER):
        for pw in powerups:
            if pw["y"] >= VIEW_H:
                p_color = (0, 255, 100) if pw["type"] == "HEAL" else ((255, 220, 0) if pw["type"] == "TRIPLE" else ((255, 140, 0) if pw["type"] == "SPEED" else (0, 200, 255)))
                pygame.draw.circle(surf_bottom, p_color, (int(pw["x"]), int(pw["y"] - VIEW_H)), 12)
                txt_pw = font.render(pw["type"][0], True, (0, 0, 0))
                surf_bottom.blit(txt_pw, (int(pw["x"]) - 5, int(pw["y"] - VIEW_H) - 10))

        for pb in player_bullets:
            if pb["y"] >= VIEW_H:
                pygame.draw.rect(surf_bottom, pb["color"], (pb["x"] - 3, pb["y"] - VIEW_H, 6, 18))

        for eb in enemy_bullets:
            if eb["y"] >= VIEW_H:
                pygame.draw.circle(surf_bottom, eb["color"], (int(eb["x"]), int(eb["y"] - VIEW_H)), eb["r"])

        for exp in explosions:
            if exp["y"] >= VIEW_H:
                y_bot = int(exp["y"] - VIEW_H)
                pygame.draw.circle(surf_bottom, exp["color"], (int(exp["x"]), y_bot), int(exp["radius"]), width=2)

        ticks = pygame.time.get_ticks()
        for p_curr in ([p1, p2] if is_coop_mode else [p1]):
            if p_curr["hp"] > 0 and p_curr["invulnerable"] % 6 < 3:
                px_rel, py_rel = int(p_curr["x"]), int(p_curr["y"] - VIEW_H)

                if p_curr["shield"]:
                    pygame.draw.circle(surf_bottom, (0, 200, 255), (px_rel, py_rel + 2), 20, width=2)

                if p_curr["skin_frames"]:
                    frame_idx = (ticks // 100) % len(p_curr["skin_frames"])
                    curr_frame = p_curr["skin_frames"][frame_idx]
                    s_rect = curr_frame.get_rect(center=(px_rel, py_rel))
                    surf_bottom.blit(curr_frame, s_rect)
                else:
                    pygame.draw.circle(surf_bottom, p_curr["color"], (px_rel - 5, py_rel - 4), 7)
                    pygame.draw.circle(surf_bottom, p_curr["color"], (px_rel + 5, py_rel - 4), 7)
                    pygame.draw.polygon(surf_bottom, p_curr["color"], [(px_rel - 12, py_rel - 2), (px_rel + 12, py_rel - 2), (px_rel, py_rel + 12)])

                txt_pname = font.render(p_curr["name"], True, (255, 255, 255))
                surf_bottom.blit(txt_pname, (px_rel - (txt_pname.get_width() // 2), py_rel + 18))

        # HUD HP
        t_hp1 = font.render(f"{p1['name']} HP: {p1['hp']}/{max_hp}", True, p1["color"])
        surf_bottom.blit(t_hp1, (100, VIEW_H - 65))
        pygame.draw.rect(surf_bottom, (80, 0, 0), (280, VIEW_H - 62, 140, 20))
        pygame.draw.rect(surf_bottom, p1["color"], (280, VIEW_H - 62, int(140 * (p1["hp"] / max_hp)), 20))

        if is_coop_mode:
            t_hp2 = font.render(f"{p2['name']} HP: {p2['hp']}/{max_hp}", True, p2["color"])
            surf_bottom.blit(t_hp2, (VIEW_W - 500, VIEW_H - 65))
            pygame.draw.rect(surf_bottom, (0, 0, 80), (VIEW_W - 250, VIEW_H - 62, 140, 20))
            pygame.draw.rect(surf_bottom, p2["color"], (VIEW_W - 250, VIEW_H - 62, int(140 * (p2["hp"] / max_hp)), 20))

    # OVERLAYS DE MENU E PÓDIO DE HIGH SCORES
    if game_state == STATE_MENU:
        t_m1 = font_title.render("SELECIONE O MODO DE JOGO", True, (255, 255, 0))
        surf_bottom.blit(t_m1, (VIEW_W // 2 - 320, VIEW_H // 2 - 240))

        t_opt1 = font_large.render("[1] MODO SOLO (1 PLAYER)", True, (0, 255, 200))
        t_opt2 = font_large.render("[2] MODO CO-OP (2 PLAYERS)", True, (255, 100, 200))
        surf_bottom.blit(t_opt1, (VIEW_W // 2 - 240, VIEW_H // 2 - 170))
        surf_bottom.blit(t_opt2, (VIEW_W // 2 - 240, VIEW_H // 2 - 120))

        # Atalhos de Display
        t_disp_info = font.render(f"AJUSTES DE TELA: [F1] Inverter ({'Ativo' if swap_screens else 'Padrao'}) | [F2] Rotacao ({rotation_angle} deg) | [F3] Resolução | [F11] Fullscreen", True, (180, 180, 180))
        surf_bottom.blit(t_disp_info, (VIEW_W // 2 - (t_disp_info.get_width() // 2), VIEW_H // 2 - 60))

        # RENDERIZAÇÃO DO PÓDIO (TOP 5 SOLO & TOP 5 CO-OP)
        t_podium_head = font_large.render("--- PODIO DE RECORDES (TOP 5) ---", True, (255, 215, 0))
        surf_bottom.blit(t_podium_head, (VIEW_W // 2 - (t_podium_head.get_width() // 2), VIEW_H // 2 - 10))

        # Coluna Solo
        t_s_head = font.render("[ MODO SOLO ]", True, (0, 255, 200))
        surf_bottom.blit(t_s_head, (VIEW_W // 2 - 500, VIEW_H // 2 + 35))
        for idx, rec in enumerate(highscores.get("solo", [])[:5]):
            color = (255, 220, 0) if idx == 0 else (200, 200, 200)
            txt_entry = font.render(f"{idx+1}º. {rec['name']} - {rec['score']} PTS (R{rec['round']})", True, color)
            surf_bottom.blit(txt_entry, (VIEW_W // 2 - 520, VIEW_H // 2 + 70 + (idx * 32)))

        # Coluna Co-op
        t_c_head = font.render("[ MODO CO-OP (SOMA) ]", True, (255, 100, 200))
        surf_bottom.blit(t_c_head, (VIEW_W // 2 + 120, VIEW_H // 2 + 35))
        for idx, rec in enumerate(highscores.get("coop", [])[:5]):
            color = (255, 220, 0) if idx == 0 else (200, 200, 200)
            txt_entry = font.render(f"{idx+1}º. {rec['name']} - {rec['score']} PTS (R{rec['round']})", True, color)
            surf_bottom.blit(txt_entry, (VIEW_W // 2 + 100, VIEW_H // 2 + 70 + (idx * 32)))

    elif game_state == STATE_CUSTOMIZE:
        p_label = f"P{cust_player} ({'VERMELHO' if cust_player==1 else 'AZUL'})"
        t_c_title = font_title.render(f"CONFIGURAR {p_label}", True, (255, 255, 255))
        surf_bottom.blit(t_c_title, (VIEW_W // 2 - 260, VIEW_H // 2 - 160))

        if cust_step == 0:
            c_name, c_rgb = COLOR_PALETTE[cust_color_idx]
            t_s0 = font_large.render("1. ESCOLHA A COR DO TIRO / ALMA:", True, (200, 200, 200))
            t_cval = font_title.render(f"<  {c_name.upper()}  >", True, c_rgb)
            t_sub0 = font.render("Use as Setas (Esquerda/Direita) para mudar e ENTER para confirmar", True, (180, 180, 180))
            surf_bottom.blit(t_s0, (VIEW_W // 2 - 280, VIEW_H // 2 - 60))
            surf_bottom.blit(t_cval, (VIEW_W // 2 - 150, VIEW_H // 2))
            surf_bottom.blit(t_sub0, (VIEW_W // 2 - 300, VIEW_H // 2 + 80))

        elif cust_step == 1:
            sk_path = available_skins[cust_skin_idx]
            sk_label = "CORAÇAO PADRAO" if sk_path == "DEFAULT_HEART" else os.path.basename(sk_path)
            t_s1 = font_large.render("2. ESCOLHA A SKIN DO PERSONAGEM (GIF/PNG):", True, (200, 200, 200))
            t_skval = font_title.render(f"<  {sk_label}  >", True, (0, 255, 150))

            sk_frames = load_and_scale_skin(sk_path, target_size=(56, 56))
            if sk_frames:
                frame_idx = (pygame.time.get_ticks() // 100) % len(sk_frames)
                surf_bottom.blit(sk_frames[frame_idx], (VIEW_W // 2 - 28, VIEW_H // 2 + 10))
            else:
                c_rgb = COLOR_PALETTE[cust_color_idx][1]
                pygame.draw.circle(surf_bottom, c_rgb, (VIEW_W // 2 - 10, VIEW_H // 2 + 30), 14)
                pygame.draw.circle(surf_bottom, c_rgb, (VIEW_W // 2 + 10, VIEW_H // 2 + 30), 14)
                pygame.draw.polygon(surf_bottom, c_rgb, [(VIEW_W // 2 - 24, VIEW_H // 2 + 34), (VIEW_W // 2 + 24, VIEW_H // 2 + 34), (VIEW_W // 2, VIEW_H // 2 + 60)])

            t_sub1 = font.render("Suporta GIFs animados e imagens da pasta Skins/ | ENTER para confirmar", True, (180, 180, 180))
            surf_bottom.blit(t_s1, (VIEW_W // 2 - 340, VIEW_H // 2 - 60))
            surf_bottom.blit(t_skval, (VIEW_W // 2 - 220, VIEW_H // 2 - 10))
            surf_bottom.blit(t_sub1, (VIEW_W // 2 - 340, VIEW_H // 2 + 90))

        elif cust_step == 2:
            t_s2 = font_large.render("3. DIGITE SEU NOME / APELIDO:", True, (200, 200, 200))
            t_name_box = font_title.render(f"> {active_text_input}_", True, (255, 220, 0))
            t_sub2 = font.render("Pressione ENTER para Salvar e Iniciar", True, (180, 180, 180))
            surf_bottom.blit(t_s2, (VIEW_W // 2 - 240, VIEW_H // 2 - 60))
            surf_bottom.blit(t_name_box, (VIEW_W // 2 - 150, VIEW_H // 2))
            surf_bottom.blit(t_sub2, (VIEW_W // 2 - 180, VIEW_H // 2 + 80))

    elif game_state == STATE_PAUSED:
        s_overlay = pygame.Surface((VIEW_W, VIEW_H), pygame.SRCALPHA)
        s_overlay.fill((0, 0, 0, 180)); surf_bottom.blit(s_overlay, (0, 0))
        t_p = font_title.render("[ JOGO PAUSADO ]", True, (255, 200, 0))
        t_p_sub = font_large.render("Pressione 'P' / START para Continuar | 'R' / ESPACO para Menu Inicial", True, (255, 255, 255))
        surf_bottom.blit(t_p, (VIEW_W // 2 - 200, VIEW_H // 2 - 60))
        surf_bottom.blit(t_p_sub, (VIEW_W // 2 - 480, VIEW_H // 2 + 20))

    elif game_state == STATE_GAMEOVER:
        s_overlay = pygame.Surface((VIEW_W, VIEW_H), pygame.SRCALPHA)
        s_overlay.fill((50, 0, 0, 180)); surf_bottom.blit(s_overlay, (0, 0))
        txt_go = font_title.render("[ GAME OVER ]", True, (255, 50, 50))
        txt_restart = font_large.render("Pressione 'R', ESPACO ou START para voltar ao Menu Inicial", True, (255, 255, 255))
        surf_bottom.blit(txt_go, (VIEW_W // 2 - 170, VIEW_H // 2 - 60))
        surf_bottom.blit(txt_restart, (VIEW_W // 2 - 480, VIEW_H // 2 + 20))

    # =========================================================================
    # --- COMPOSIÇÃO FINAL DAS TELAS (INVERSÃO, ROTAÇÃO E RESOLUÇÃO) ---
    # =========================================================================
    if profile.message or (profile.sdk and game_state == STATE_MENU):
        hint = profile.message or f"{profile.name}  |  Selecione o modo para retomar a última fase."
        label = font.render(hint, True, (255, 224, 155))
        surf_bottom.blit(label, label.get_rect(midbottom=(VIEW_W // 2, VIEW_H - 20)))
    if not swap_screens:
        full_canvas.blit(surf_top, (0, 0))
        full_canvas.blit(surf_bottom, (0, VIEW_H))
    else:
        full_canvas.blit(surf_bottom, (0, 0))
        full_canvas.blit(surf_top, (0, VIEW_H))

    # LINHA AMARELA DIVISÓRIA
    pygame.draw.line(full_canvas, (255, 255, 0), (0, VIEW_H), (VIEW_W, VIEW_H), width=6)

    # APLICAÇÃO DA ROTAÇÃO SOLICITADA (0, 90, 180, 270)
    presenter.present(pygame, full_canvas, screen, rotation_angle)

pygame.quit()
sys.exit()
