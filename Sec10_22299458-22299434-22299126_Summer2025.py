#3D Tank Battle Arena
from OpenGL.GL import *
from OpenGL.GLUT import *
from OpenGL.GLU import *
import random, math
import time
# -----------------------------------------------------Global Vars--------------------------------------------------------
WINDOW_W, WINDOW_H = 1024, 720
tile_size = 50
num_tiles = 30
floor_extent = tile_size * num_tiles // 2
player_pos = [0, 0, 0]
player_angle = 0
player_life = 5
game_score = 0
bullets_missed = 0
game_over = False
third_person = True
bullets = []
current_wave = 1
max_waves = 5
player_health = 100
player_max_health = 100
player_ammo = 50
enemy_damage_per_wave = [7, 7, 8, 9, 12]
enemy_count_per_wave = [2, 3, 4, 5, 6]
enemies = []
enemy_pulse = [1.0 for _ in range(5)]
camera_pos = [0, 500, 500]
camera_height = 500
camera_angle = 0
fovY = 100
god_mode = False
paused = False
powerup = None  # dict: {type, pos, active, ttl}
health_drop = None  # dict: {pos, active}
effect_message = ""
effect_message_timer = 0
double_damage_timer = 0
speed_boost_timer = 0
player_move_speed = 10
key_states = {'w': False, 's': False, 'a': False, 'd': False}
# Cover geometry AABBs: (minx, miny, maxx, maxy, minz, maxz)
cover_objects = []
tank_type = None  # "LIGHT", "HEAVY", "ASSAULT"
show_tank_menu = True
player_fire_cooldown = 0
player_fire_delay = 0.25  # default, will be set per tank type
player_bullet_damage = 50  # default, will be set per tank type
#---------------------------------------------------------functions ekhane define kora-----------------------------------------------------

def draw_text(x, y, text, font=GLUT_BITMAP_HELVETICA_18):
    glColor3f(1,1,1)
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, WINDOW_W, 0, WINDOW_H)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    glRasterPos2f(x, y)
    for ch in text:
        glutBitmapCharacter(font, ord(ch))
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)

def draw_health_bar(x, y, z, health, max_health, width=40, height=6):
    glPushMatrix()
    glTranslatef(x, y, z)
    glRotatef(90, 1, 0, 0)  # Rotate 90 degrees around Y axis
    # Background (gray)
    glColor3f(0.2, 0.2, 0.2)
    glBegin(GL_QUADS)
    glVertex3f(-width/2, -2, 0)
    glVertex3f(width/2, -2, 0)
    glVertex3f(width/2, height-2, 0)
    glVertex3f(-width/2, height-2, 0)
    glEnd()
    # Health (green/red)
    health_ratio = max(0, health / max_health)
    if health_ratio > 0.5:
        glColor3f(0.2, 0.8, 0.2)
    else:
        glColor3f(0.9, 0.2, 0.2)
    glBegin(GL_QUADS)
    glVertex3f(-width/2, -2, 0.1)
    glVertex3f(-width/2 + width * health_ratio, -2, 0.1)
    glVertex3f(-width/2 + width * health_ratio, height-2, 0.1)
    glVertex3f(-width/2, height-2, 0.1)
    glEnd()
    glPopMatrix()

def draw_floor_and_walls():
    # Checker pattern floor with dirt colors
    light_dirt = (0.82, 0.71, 0.55)  # light dirt
    dark_dirt = (0.54, 0.42, 0.23)   # dark dirt
    for i in range(-floor_extent, floor_extent, tile_size):
        for j in range(-floor_extent, floor_extent, tile_size):
            if ((i // tile_size) + (j // tile_size)) % 2 == 0:
                glColor3f(*light_dirt)
            else:
                glColor3f(*dark_dirt)
            glBegin(GL_QUADS)
            glVertex3f(i, j, 0)
            glVertex3f(i + tile_size, j, 0)
            glVertex3f(i + tile_size, j + tile_size, 0)
            glVertex3f(i, j + tile_size, 0)
            glEnd()
    # Boundary walls
    wall_height = 100
    wall_thickness = 10
    # West wall (left) - light gray
    glColor3f(0.85, 0.85, 0.85)
    glPushMatrix()
    glTranslatef(-floor_extent - wall_thickness/2, 0, wall_height/2)
    glScalef(wall_thickness, floor_extent * 2, wall_height)
    glutSolidCube(1)
    glPopMatrix()
    # East wall (right) - light gray
    glColor3f(0.85, 0.85, 0.85)
    glPushMatrix()
    glTranslatef(floor_extent + wall_thickness/2, 0, wall_height/2)
    glScalef(wall_thickness, floor_extent * 2, wall_height)
    glutSolidCube(1)
    glPopMatrix()
    # North wall (top) - dark gray
    glColor3f(0.25, 0.25, 0.25)
    glPushMatrix()
    glTranslatef(0, floor_extent + wall_thickness/2, wall_height/2)
    glScalef(floor_extent * 2, wall_thickness, wall_height)
    glutSolidCube(1)
    glPopMatrix()
    # South wall (bottom) - dark gray
    glColor3f(0.25, 0.25, 0.25)
    glPushMatrix()
    glTranslatef(0, -floor_extent - wall_thickness/2, wall_height/2)
    glScalef(floor_extent * 2, wall_thickness, wall_height)
    glutSolidCube(1)
    glPopMatrix()

def add_cover_aabb(minx, miny, maxx, maxy, minz, maxz):
    cover_objects.append([minx, miny, maxx, maxy, minz, maxz])

def aabb_from_center_size(cx, cy, sx, sy, sz, yaw_deg=0):
    # Axis-aligned approximation even if visually rotated; keep bullets cover simple
    halfx, halfy = sx * 0.5, sy * 0.5
    return [cx - halfx, cy - halfy, cx + halfx, cy + halfy, 0, sz]

def draw_box_scaled(color, cx, cy, cz, sx, sy, sz, yaw_deg=0):
    glPushMatrix()
    glTranslatef(cx, cy, cz)
    if yaw_deg != 0:
        glRotatef(yaw_deg, 0, 0, 1)
    glScalef(sx, sy, sz)
    glColor3f(*color)
    glutSolidCube(1)
    glPopMatrix()

def draw_enemy(enemy, pulse=1.0):
    x, y, z = enemy['pos']
    if enemy['health'] <= 0:
        # Draw a black box for dead enemy
        glPushMatrix()
        glTranslatef(x, y, z + 15)
        glColor3f(0, 0, 0)
        glScalef(30, 40, 30)
        glutSolidCube(1)
        glPopMatrix()
        return

    glPushMatrix()
    glTranslatef(x, y, z)
    # Base of the tank (rectangular prism)
    glPushMatrix()
    glColor3f(0.0, 0.0, 0.5) # Dark blue
    glTranslatef(0, 0, 15)
    glScalef(30, 40, 30) # Length, Width, Height
    glRotatef(90,0,0,1)
    glutSolidCube(1)
    glPopMatrix()
    # Turret (cylinder on top of the base)
    glPushMatrix()
    glColor3f(0.2, 0.3, 0.5) # Dark blue
    glTranslatef(0, 0, 30) # Position on top of the base
    glRotatef(90, 0, 0, 1) # Rotate to stand upright
    gluCylinder(gluNewQuadric(), 15, 15, 15, 20, 20) # Radius, height
    glPopMatrix()
    # Cannon (cylinder extending from the turret)
    glPushMatrix()
    glColor3f(0.4, 0.5, 0.5) # Dark blue
    glTranslatef(0, 0, 35) # Position relative to the turret
    glRotatef(90, 0, 1, 0) # Rotate to point forward
    gluCylinder(gluNewQuadric(), 5, 5, 40, 10, 10) # Radius, height (length of cannon)
    glPopMatrix()
    glPopMatrix()
    draw_health_bar(x, y, z+70, enemy['health'], 100)

def draw_player(x, y, z, angle, lying=False):
    glPushMatrix()
    glTranslatef(x, y, z)
    glRotatef(angle, 0, 0, 1)

    global tank_type
    if tank_type == "HEAVY":
        # Bigger, bulkier tank
        # Body
        glPushMatrix()
        glColor3f(0.25, 0.2, 0.2) # Dark brown
        glTranslatef(0, 0, 22)
        glScalef(45, 60, 44)
        glRotatef(90,0,0,1)
        glutSolidCube(1)
        glPopMatrix()
        # Turret
        glPushMatrix()
        glColor3f(0.35, 0.3, 0.25)
        glTranslatef(0, 0, 44)
        glRotatef(90, 0, 0, 1)
        gluCylinder(gluNewQuadric(), 22, 22, 20, 20, 20)
        glPopMatrix()
        # Cannon (single, thick)
        glPushMatrix()
        glColor3f(0.45, 0.4, 0.3)
        glTranslatef(0, 0, 54)
        glRotatef(90, 0, 1, 0)
        gluCylinder(gluNewQuadric(), 8, 8, 55, 10, 10)
        glPopMatrix()
    elif tank_type == "ASSAULT":
        # Same as light, but with two barrels
        # Body
        glPushMatrix()
        glColor3f(0.2, 0.3, 0.1) # Dark green
        glTranslatef(0, 0, 15)
        glScalef(30, 40, 30)
        glRotatef(90,0,0,1)
        glutSolidCube(1)
        glPopMatrix()
        # Turret
        glPushMatrix()
        glColor3f(0.3, 0.4, 0.2)
        glTranslatef(0, 0, 30)
        glRotatef(90, 0, 0, 1)
        gluCylinder(gluNewQuadric(), 15, 15, 15, 20, 20)
        glPopMatrix()
        # Two cannons
        for offset in [-7, 7]:
            glPushMatrix()
            glTranslatef(0, offset, 35)
            glColor3f(0.4, 0.5, 0.3)
            glRotatef(90, 0, 1, 0)
            gluCylinder(gluNewQuadric(), 5, 5, 40, 10, 10)
            glPopMatrix()
    else:
        # LIGHT (default)
        glPushMatrix()
        glColor3f(0.2, 0.3, 0.1) # Dark green
        glTranslatef(0, 0, 15)
        glScalef(30, 40, 30)
        glRotatef(90,0,0,1)
        glutSolidCube(1)
        glPopMatrix()
        # Turret
        glPushMatrix()
        glColor3f(0.3, 0.4, 0.2)
        glTranslatef(0, 0, 30)
        glRotatef(90, 0, 0, 1)
        gluCylinder(gluNewQuadric(), 15, 15, 15, 20, 20)
        glPopMatrix()
        # Cannon (single)
        glPushMatrix()
        glColor3f(0.4, 0.5, 0.3)
        glTranslatef(0, 0, 35)
        glRotatef(90, 0, 1, 0)
        gluCylinder(gluNewQuadric(), 5, 5, 40, 10, 10)
        glPopMatrix()
    glPopMatrix()

def spawn_wave(wave):
    global enemies, player_ammo, player_health, player_max_health, powerup, health_drop
    count = enemy_count_per_wave[wave-1]
    enemies = []
    for _ in range(count):
        ex = random.randint(-floor_extent+50, floor_extent-50)
        ey = random.randint(-floor_extent+50, floor_extent-50)
        ez = 15
        enemies.append({
            'pos': [ex, ey, ez],
            'health': 100,
            'state': 'chasing',
            'cooldown': 0.0
        })
    player_ammo = 50
    player_health = player_max_health  # refill health every wave
    powerup = None
    health_drop = None
    # Drop random item on waves 2, 4, 5
    if wave in [2, 4, 5]:
        item_type = random.choice(["DOUBLE", "SPEED"])
        px = random.randint(-floor_extent+100, floor_extent-100)
        py = random.randint(-floor_extent+100, floor_extent-100)
        powerup = {
            "type": item_type,
            "pos": [px, py, 20],
            "active": True,
            "ttl": 30  # seconds to live
        }
# --- Health drop logic ---
def maybe_spawn_health_drop():
    global health_drop
    if health_drop and health_drop["active"]:
        return
    px = random.randint(-floor_extent+100, floor_extent-100)
    py = random.randint(-floor_extent+100, floor_extent-100)
    health_drop = {
        "pos": [px, py, 20],
        "active": True
    }

# --- Draw powerup items ---
def draw_powerup_item(pu):
    if not pu or not pu["active"]:
        return
    glPushMatrix()
    x, y, z = pu["pos"]
    glTranslatef(x, y, z)
    # Breathing effect
    scale = 1.0 + 0.2 * math.sin(time.time()*3)
    glScalef(scale, scale, scale)
    glRotatef((time.time()*60) % 360, 0, 0, 1)
    if pu["type"] == "DOUBLE":
        glColor3f(0.0, 1.0, 0.0)
        glutSolidSphere(15, 20, 20)
    elif pu["type"] == "SPEED":
        glColor3f(0.0, 0.6, 1.0)
        glutSolidCube(22)
    glPopMatrix()

def draw_health_drop(hd):
    if not hd or not hd["active"]:
        return
    glPushMatrix()
    x, y, z = hd["pos"]
    glTranslatef(x, y, z)
    scale = 1.0 + 0.2 * math.sin(time.time()*3)
    glScalef(scale, scale, scale)
    glRotatef((time.time()*60) % 360, 0, 0, 1)
    glRotatef(90, 0, 1, 0)
    # Draw 3D red cross
    glColor3f(1.0, 0.0, 0.0)
    # Vertical bar
    glPushMatrix()
    glScalef(8, 28, 8)
    glutSolidCube(2)
    glPopMatrix()
    # Horizontal bar
    glPushMatrix()
    glScalef(28, 8, 8)
    glutSolidCube(2)
    glPopMatrix()
    glPopMatrix()

# --- Wave System ---
def spawn_wave(wave):
    global enemies, player_ammo, player_health, player_max_health, powerup, health_drop
    count = enemy_count_per_wave[wave-1]
    enemies = []
    for _ in range(count):
        ex = random.randint(-floor_extent+50, floor_extent-50)
        ey = random.randint(-floor_extent+50, floor_extent-50)
        ez = 15
        enemies.append({
            'pos': [ex, ey, ez],
            'health': 100,
            'state': 'chasing',
            'cooldown': 0.0
        })
    player_ammo = 50
    player_health = player_max_health  # refill health every wave
    powerup = None
    health_drop = None
    # Drop random item on waves 2, 4, 5
    if wave in [2, 4, 5]:
        item_type = random.choice(["DOUBLE", "SPEED"])
        px = random.randint(-floor_extent+100, floor_extent-100)
        py = random.randint(-floor_extent+100, floor_extent-100)
        powerup = {
            "type": item_type,
            "pos": [px, py, 20],
            "active": True,
            "ttl": 30  # seconds to live
        }

def next_wave():
    global current_wave, max_waves, game_over
    if current_wave < max_waves:
        current_wave += 1
        spawn_wave(current_wave)
    else:
        game_over = True


def draw_tank_menu():
    glClearColor(0.1, 0.1, 0.15, 1.0)
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glLoadIdentity()
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, WINDOW_W, 0, WINDOW_H)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    draw_text(WINDOW_W//2 - 180, WINDOW_H//2 + 80, "Select Your Tank Type:", GLUT_BITMAP_TIMES_ROMAN_24)
    draw_text(WINDOW_W//2 - 120, WINDOW_H//2 + 30, "1. Light (Standard Tank)")
    draw_text(WINDOW_W//2 - 120, WINDOW_H//2 - 10, "2. Heavy (Bigger, Stronger)")
    draw_text(WINDOW_W//2 - 120, WINDOW_H//2 - 50, "3. Assault (Twin Barrel)")
    draw_text(WINDOW_W//2 - 120, WINDOW_H//2 - 100, "Press 1, 2, or 3 to select.")
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)
    glutSwapBuffers()

def draw_pillars():
    # Four rectangular pillars at corners within the walls
    pillar_w, pillar_d, pillar_h = 30, 30, 120
    z_center = pillar_h * 0.5
    margin = floor_extent - 100
    positions = [
        (-margin, -margin),
        (-margin,  margin),
        ( margin, -margin),
        ( margin,  margin),
    ]
    color = (0.6, 0.6, 0.6)
    for (x, y) in positions:
        draw_box_scaled(color, x, y, z_center, pillar_w, pillar_d, pillar_h)
        add_cover_aabb(*aabb_from_center_size(x, y, pillar_w, pillar_d, pillar_h))

def draw_broken_wall1():
    # Broken wall made of 3 staggered blocks
    block_w, block_d, block_h = 160, 25, 60
    z_center = block_h * 0.5
    base_x = 0
    base_y = floor_extent - 180
    color = (0.5, 0.4, 0.3)
    # Three segments with gaps and slight rotation for a "broken" feel
    segments = [
        (base_x - 220, base_y, 0),
        (base_x,       base_y, 8),
        (base_x + 220, base_y, -5),
    ]
    for (cx, cy, yaw) in segments:
        draw_box_scaled(color, cx, cy, z_center, block_w, block_d, block_h, yaw)
        # Use axis-aligned AABB (ignores yaw) to simplify cover collision
        add_cover_aabb(*aabb_from_center_size(cx, cy, block_w, block_d, block_h))

def draw_broken_wall2():
    # Another broken wall along left side
    block_w, block_d, block_h = 140, 25, 80
    z_center = block_h * 0.5
    base_x = -floor_extent + 180
    base_y = 0
    color = (0.45, 0.45, 0.55)
    segments = [
        (base_x, base_y - 240, 90),
        (base_x, base_y,        82),
        (base_x, base_y + 240,  95),
    ]
    for (cx, cy, yaw) in segments:
        draw_box_scaled(color, cx, cy, z_center, block_w, block_d, block_h, yaw)
        add_cover_aabb(*aabb_from_center_size(cx, cy, block_w, block_d, block_h))


def draw_bullet(x, y, z, angle):
    # Draw main bullet (black)
    glPushMatrix()
    glTranslatef(x, y, z)
    glRotatef(angle, 0, 0, 1)
    glColor3f(0, 0, 0)
    glutSolidCube(10)
    glPopMatrix()
    # Draw trailing particles (red, orange, yellow)
    for i, color in enumerate([(1,0,0), (1,0.5,0), (1,1,0)]):  # Red, Orange, Yellow
        # Each particle is offset further behind the bullet
        offset = -15 * (i+1)
        px = x + offset * math.cos(math.radians(angle))
        py = y + offset * math.sin(math.radians(angle))
        pz = z
        glPushMatrix()
        glTranslatef(px, py, pz)
        glColor3f(*color)
        glutSolidCube(7)
        glPopMatrix()

def setupCamera():
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(fovY, WINDOW_W/WINDOW_H, 0.1, 2000)
    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()
    if third_person:
        radius = 500
        cam_x = radius * math.cos(math.radians(camera_angle))
        cam_y = radius * math.sin(math.radians(camera_angle))
        cam_z = camera_pos[2]
        gluLookAt(cam_x, cam_y, cam_z, 0, 0, 0, 0, 0, 1)
    else:
        px, py, pz = player_pos
        cam_forward = -15
        cam_height = pz + 75 # Raise camera higher
        right_offset = 20 # camera ektu angle kore side e ane

        
        use_angle = player_angle

        rad = math.radians(use_angle)
        right_x = -math.sin(rad)
        right_y = math.cos(rad)

        cam_x = px + cam_forward * math.cos(rad) + right_offset * right_x
        cam_y = py + cam_forward * math.sin(rad) + right_offset * right_y
        cam_z = cam_height

        look_at_x = px + (cam_forward + 10) * math.cos(rad) + right_offset * right_x
        look_at_y = py + (cam_forward + 10) * math.sin(rad) + right_offset * right_y
        look_at_z = cam_height

        gluLookAt(cam_x, cam_y, cam_z, look_at_x, look_at_y, look_at_z, 0, 0, 1)



def player_hits_cover(nx, ny, nz):
    """Check if the player's bounding box at (nx, ny, nz) collides with any cover object."""
    # Player's bounding box (approximate as a 30x40 rectangle, height ignored for ground collision)
    player_halfx = 15
    player_halfy = 20
    minx, maxx = nx - player_halfx, nx + player_halfx
    miny, maxy = ny - player_halfy, ny + player_halfy
    minz, maxz = nz, nz + 30  # player height

    for (cx1, cy1, cx2, cy2, cz1, cz2) in cover_objects:
        # Check for AABB overlap in X and Y (ignore Z for ground collision)
        if (maxx > cx1 and minx < cx2 and
            maxy > cy1 and miny < cy2 and
            maxz > cz1 and minz < cz2):
            return True
    return False

# --- On Tank Selection, Set Health ---
def keyboardListener(key, x, y):
    global paused, god_mode
    # Toggle pause with 'P' or 'p'
    if key in [b'p', b'P']:
        paused = not paused
        return
    # Toggle God Mode with 'G' or 'g'
    if key in [b'g', b'G']:
        god_mode = not god_mode
        return
    
    if paused:
        return

    global player_pos, player_angle, game_over, tank_type, show_tank_menu
    global player_health, player_max_health, current_wave, player_ammo
    global player_fire_delay, player_bullet_damage, player_fire_cooldown
    min_pos = -floor_extent + 20
    max_pos = floor_extent - 20
    
    
    if show_tank_menu:
        if key == b'1':
            tank_type = "LIGHT"
            player_max_health = 100
            player_health = 100
            player_fire_delay = 0.5
            player_bullet_damage = 30
            player_fire_cooldown = 0
            show_tank_menu = False
            current_wave = 1
            game_over = False
            spawn_wave(current_wave)
        elif key == b'2':
            tank_type = "HEAVY"
            player_max_health = 150
            player_health = 150
            player_fire_delay = 1
            player_bullet_damage = 50
            player_fire_cooldown = 0
            show_tank_menu = False
            current_wave = 1
            game_over = False
            spawn_wave(current_wave)
        elif key == b'3':
            tank_type = "ASSAULT"
            player_max_health = 100
            player_health = 100
            player_fire_delay = 0.5
            player_bullet_damage = 30
            player_fire_cooldown = 0
            show_tank_menu = False
            current_wave = 1
            game_over = False
            spawn_wave(current_wave)
        glutPostRedisplay()
        return
    
    if game_over:
        if key == b'r':
            restart_game()
        return
    move_step = player_move_speed
    next_pos = player_pos[:]
    if key == b'w':
        next_pos[0] += move_step * math.cos(math.radians(player_angle))
        next_pos[1] += move_step * math.sin(math.radians(player_angle))
        next_pos[0] = max(min(next_pos[0], max_pos), min_pos)
        next_pos[1] = max(min(next_pos[1], max_pos), min_pos)
        if not player_hits_cover(next_pos[0], next_pos[1], next_pos[2]):
            player_pos[0], player_pos[1] = next_pos[0], next_pos[1]
    if key == b's':
        next_pos[0] -= move_step * math.cos(math.radians(player_angle))
        next_pos[1] -= move_step * math.sin(math.radians(player_angle))
        next_pos[0] = max(min(next_pos[0], max_pos), min_pos)
        next_pos[1] = max(min(next_pos[1], max_pos), min_pos)
        if not player_hits_cover(next_pos[0], next_pos[1], next_pos[2]):
            player_pos[0], player_pos[1] = next_pos[0], next_pos[1]
    if key == b'a':
        player_angle += 5
    if key == b'd':
        player_angle -= 5

def specialKeyListener(key, x, y):
    global camera_pos, camera_height, camera_angle
    # Camera height limit kore
    min_z = 60  # camera ground er niche jete parbena
    max_z = floor_extent * 2  # overhead view

    if key == GLUT_KEY_UP:
        camera_pos[2] = min(camera_pos[2] + 20, max_z)
    if key == GLUT_KEY_DOWN:
        camera_pos[2] = max(camera_pos[2] - 20, min_z)
    if key == GLUT_KEY_LEFT:
        camera_angle -= 5
    if key == GLUT_KEY_RIGHT:
        camera_angle += 5

def mouseListener(button, state, x, y):
    global third_person
    # Prevent mouse actions while paused
    if paused:
        return
    if button == GLUT_LEFT_BUTTON and state == GLUT_DOWN:
        fire_bullet()
    if button == GLUT_RIGHT_BUTTON and state == GLUT_DOWN:
        third_person = not third_person

def fire_bullet():
    global game_over, player_ammo, player_fire_cooldown, player_fire_delay, tank_type
    # Prevent firing while paused
    if paused or game_over or player_ammo <= 0 or player_fire_cooldown > 0:
        return
    px, py, pz = player_pos
    if tank_type == "ASSAULT":
        offsets = [-7, 7]
        for offset in offsets:
            rad = math.radians(player_angle)
            dx = -math.sin(rad) * offset
            dy =  math.cos(rad) * offset
            bullets.append([px + dx, py + dy, pz + 55, player_angle])
        player_ammo -= 2
    else:
        bullets.append([px, py, pz + 55, player_angle])
        player_ammo -= 1
    player_fire_cooldown = player_fire_delay
    print("Player Bullet Fired !!")
    if player_ammo <= 0 and any(e['health'] > 0 for e in enemies):
        game_over = True

def restart_game():
    global player_pos, player_angle, player_health, player_max_health, game_score, bullets_missed, game_over, bullets, enemies, show_tank_menu, tank_type, current_wave, player_ammo
    player_pos[:] = [0, 0, 0]
    player_angle = 0
    game_score = 0
    bullets_missed = 0
    game_over = False
    bullets = []
    show_tank_menu = True
    tank_type = None
    current_wave = 1
    player_ammo = 50

def idle():
    if not paused:
        update_game()
    glutPostRedisplay()

def bullet_hits_cover(bx, by, bz):
    for (minx, miny, maxx, maxy, minz, maxz) in cover_objects:
        if (minx <= bx <= maxx) and (miny <= by <= maxy) and (minz <= bz <= maxz):
            return True
    return False

# --- Enemy AI: Chase then Shoot ---
# ...existing code...
def update_game():
    global bullets, enemies, player_health, game_score, bullets_missed, game_over, enemy_pulse, player_angle, current_wave
    global powerup, health_drop, effect_message, effect_message_timer
    global double_damage_timer, speed_boost_timer, player_move_speed
    global player_fire_cooldown, player_bullet_damage, god_mode

    # Fire cooldown
    if player_fire_cooldown > 0:
        player_fire_cooldown -= 1/60.0
        if player_fire_cooldown < 0:
            player_fire_cooldown = 0
    # Powerup timers
    if double_damage_timer > 0:
        double_damage_timer -= 1/60.0
        if double_damage_timer <= 0:
            effect_message = ""
    if speed_boost_timer > 0:
        speed_boost_timer -= 1/60.0
        if speed_boost_timer <= 0:
            player_move_speed = 10
            effect_message = ""

    # Effect message timer
    if effect_message_timer > 0:
        effect_message_timer -= 1/60.0
        if effect_message_timer <= 0:
            effect_message = ""

    # Powerup TTL
    if powerup and powerup["active"]:
        powerup["ttl"] -= 1/60.0
        if powerup["ttl"] <= 0:
            powerup["active"] = False

    # Health drop logic
    if player_health < player_max_health * 0.5 and (not health_drop or not health_drop["active"]):
        maybe_spawn_health_drop()

    # bullets simulation
    new_bullets = []
    for b in bullets:
        if len(b) == 4:
            bx, by, bz, angle = b
            bx += 10 * math.cos(math.radians(angle))
            by += 10 * math.sin(math.radians(angle))
            hit = False
            for enemy in enemies:
                ex, ey, ez = enemy['pos']
                if enemy['health'] > 0 and math.hypot(bx-ex, by-ey) < 20:
                    # Use correct damage
                    dmg = player_bullet_damage * (2 if double_damage_timer > 0 else 1)
                    enemy['health'] -= dmg
                    enemy['health'] = max(0, enemy['health'])
                    if enemy['health'] == 0:
                        game_score += 1
                    hit = True
                    break
            if not hit and bullet_hits_cover(bx, by, bz):
                bullets_missed += 1
                continue
            if not hit and abs(bx) < floor_extent and abs(by) < floor_extent:
                new_bullets.append([bx, by, bz, angle])
            elif not hit:
                bullets_missed += 1
        elif len(b) == 5 and b[4] == True:
            bx, by, bz, angle, _ = b
            bx += 10 * math.cos(math.radians(angle))
            by += 10 * math.sin(math.radians(angle))
            # Block by cover
            if bullet_hits_cover(bx, by, bz):
                continue
            # Hit player
            if math.hypot(bx - player_pos[0], by - player_pos[1]) < 20:
                if not god_mode:
                    dmg = enemy_damage_per_wave[current_wave-1]
                    player_health -= dmg
                    player_health = max(0, player_health)
                    if player_health == 0:
                        game_over = True
                continue
            if abs(bx) < floor_extent and abs(by) < floor_extent:
                new_bullets.append([bx, by, bz, angle, True])
    bullets = new_bullets

    # Powerup pickup
    if powerup and powerup["active"]:
        px, py = player_pos[0], player_pos[1]
        x, y, z = powerup["pos"]
        if math.hypot(px-x, py-y) < 30:
            if powerup["type"] == "DOUBLE":
                double_damage_timer = 10
                effect_message = "Double Damage!"
                effect_message_timer = 1.5
            elif powerup["type"] == "SPEED":
                speed_boost_timer = 10
                player_move_speed = 20
                effect_message = "Speed Boost!"
                effect_message_timer = 1.5
            powerup["active"] = False

    # Health drop pickup
    if health_drop and health_drop["active"]:
        px, py = player_pos[0], player_pos[1]
        x, y, z = health_drop["pos"]
        if math.hypot(px-x, py-y) < 30:
            player_health = player_max_health
            effect_message = "Health Restored!"
            effect_message_timer = 1.5
            health_drop["active"] = False

    # Enemy AI: chase then shoot
    px, py = player_pos[0], player_pos[1]
    for enemy in enemies:
        if enemy['health'] <= 0:
            continue
        ex, ey, ez = enemy['pos']
        dx, dy = px-ex, py-ey
        dist = math.hypot(dx, dy)
        if enemy['state'] == 'chasing':
            if dist > 200:
                speed = 0.7
                if dist != 0:
                    ex += speed * dx / dist
                    ey += speed * dy / dist
                enemy['pos'][0] = ex
                enemy['pos'][1] = ey
            else:
                enemy['state'] = 'shooting'
        if enemy['state'] == 'shooting':
            enemy['cooldown'] -= 1/60.0
            if enemy['cooldown'] <= 0:
                enemy['cooldown'] = 5
                angle_to_player = math.degrees(math.atan2(py-ey, px-ex))
                bullets.append([ex, ey, ez+55, angle_to_player, True])
    if all(e['health'] <= 0 for e in enemies):
        next_wave()

# --- UI: Show Health and Ammo ---
def showScreen():
    if show_tank_menu:
        draw_tank_menu()
        return
    glClearColor(0.68, 0.85, 0.97, 1.0)
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glLoadIdentity()
    glViewport(0, 0, WINDOW_W, WINDOW_H)
    setupCamera()
    draw_floor_and_walls()
    draw_pillars()
    draw_broken_wall1()
    draw_broken_wall2()
    for i, enemy in enumerate(enemies):
        draw_enemy(enemy, pulse=enemy_pulse[i % len(enemy_pulse)])
    draw_player(player_pos[0], player_pos[1], player_pos[2], player_angle, lying=game_over)
    for b in bullets:
        if len(b) == 5 and b[4] == True:
            draw_bullet(b[0], b[1], b[2], b[3])
        else:
            draw_bullet(b[0], b[1], b[2], b[3])
    # Draw powerup and health drop
    draw_powerup_item(powerup)
    draw_health_drop(health_drop)

    # --- UI Health Bar ---
    # Draw as 2D overlay at top left
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, WINDOW_W, 0, WINDOW_H)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    # Health bar background
    bar_x, bar_y = 40, WINDOW_H - 50
    bar_w, bar_h = 200, 20
    glColor3f(0.2, 0.2, 0.2)
    glBegin(GL_QUADS)
    glVertex2f(bar_x, bar_y)
    glVertex2f(bar_x + bar_w, bar_y)
    glVertex2f(bar_x + bar_w, bar_y + bar_h)
    glVertex2f(bar_x, bar_y + bar_h)
    glEnd()
    # Health bar fill
    health_ratio = max(0, player_health / player_max_health)
    if health_ratio > 0.5:
        glColor3f(0.2, 0.8, 0.2)
    else:
        glColor3f(0.9, 0.2, 0.2)
    glBegin(GL_QUADS)
    glVertex2f(bar_x, bar_y)
    glVertex2f(bar_x + bar_w * health_ratio, bar_y)
    glVertex2f(bar_x + bar_w * health_ratio, bar_y + bar_h)
    glVertex2f(bar_x, bar_y + bar_h)
    glEnd()
    # Health text
    glColor3f(1, 1, 1)
    draw_text(bar_x + 60, bar_y + 3, f"Health: {player_health}/{player_max_health}")
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)

    # --- Rest of UI ---
    draw_text(10, WINDOW_H - 60, f"Ammo: {player_ammo}/50")
    draw_text(10, WINDOW_H - 90, f"Wave: {current_wave}/{max_waves}")
    draw_text(10, WINDOW_H - 120, f"Score: {game_score}")
    if effect_message:
        draw_text(WINDOW_W//2 - 80, WINDOW_H//2 + 120, effect_message, GLUT_BITMAP_TIMES_ROMAN_24)
    if game_over:
        draw_text(WINDOW_W//2 - 80, WINDOW_H//2, "GAME OVER!", GLUT_BITMAP_TIMES_ROMAN_24)
        draw_text(WINDOW_W//2 - 120, WINDOW_H//2 - 40, "Press 'R' to Restart", GLUT_BITMAP_HELVETICA_18)
    if paused:
        draw_text(WINDOW_W//2 - 60, WINDOW_H//2, "Paused", GLUT_BITMAP_TIMES_ROMAN_24)
    if god_mode:
        draw_text(10, WINDOW_H - 150, "GOD MODE ACTIVE", GLUT_BITMAP_HELVETICA_18)
    
    glutSwapBuffers()


def main():
    global enemies, cover_objects
    glutInit()
    glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGB | GLUT_DEPTH)
    glutInitWindowSize(WINDOW_W, WINDOW_H)
    glutInitWindowPosition(0, 0)
    wind = glutCreateWindow(b"3D OpenGL Game Assignment")
    enemies = []  # <-- FIXED: Let spawn_wave() handle enemy creation
    cover_objects = []
    draw_pillars()
    draw_broken_wall1()
    draw_broken_wall2()
    glutDisplayFunc(showScreen)
    glutKeyboardFunc(keyboardListener)
    glutSpecialFunc(specialKeyListener)
    glutMouseFunc(mouseListener)
    glutIdleFunc(idle)
    glutMainLoop()


if __name__ == "__main__":
    main()
    