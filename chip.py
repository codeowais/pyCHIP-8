#   pyCHIP-8
#   https://github.com/codeowais/pyCHIP-8
#   17-12-2025 (Wed) at 21:20:52

import pygame
import numpy as np
import random
import configparser
import os

#----------------------
#   Load config.ini    
#----------------------
config = configparser.ConfigParser()
config.read(os.path.join(os.path.dirname(__file__), "config.ini"))

def get_int(section, key, default):
    return config.getint(section, key, fallback=default)

def get_str(section, key, default):
    return config.get(section, key, fallback=default)

def get_color(section, key, default):
    try:
        value = config.get(section, key).strip()
        # HEX color
        if value.startswith("#"):
            value = value.lstrip("#")
            if len(value) == 3:
                value = "".join(c*2 for c in value)
            return tuple(int(value[i:i+2], 16) for i in (0, 2, 4))
        # RGB color
        return tuple(map(int, value.split(",")))
    except Exception as e:
        if verbose:
            print(f"[CONFIG] Invalid color {section}.{key}: {e}")
        return default
    
CPU_HZ = get_int("emulator", "CPU_HZ", 500)
FPS = get_int("emulator", "FPS", 60)
CYCLES_PER_FRAME = CPU_HZ // FPS

ROM_QUIRKS = get_int("emulator", "ROM_QUIRKS", 0)
SCALE = get_int("emulator", "SCALE", 10)

scanlines = get_int("emulator", "scanlines", 0)
ghosting = get_int("emulator", "ghosting", 0)
CRT_MODE = get_int("emulator", "CRT_MODE", 1)
if CRT_MODE:
    scanlines = 1
    ghosting = 1
verbose = get_int("emulator", "verbose", 0)

rom_path = get_str("emulator", "rom_path", "")
on_color = get_color("colors", "on_color", (255, 255, 255))
off_color = get_color("colors", "off_color", (0, 0, 0))

#---------------------
#   Initialization    
#---------------------
memory = bytearray(4096)
V = bytearray(16)
I = 0x0
pc = 0x200

stack = [0] * 16
stackPointer  = 0

delayTimer = 0
soundTimer = 0

keys = bytearray(16)

WIDTH = 64
HEIGHT = 32
display = bytearray(WIDTH*HEIGHT)

waiting_for_key = False
waiting_register = 0

fontset = [
  0xF0,0x90,0x90,0x90,0xF0,  # 0
  0x20,0x60,0x20,0x20,0x70,  # 1
  0xF0,0x10,0xF0,0x80,0xF0,  # 2
  0xF0,0x10,0xF0,0x10,0xF0,  # 3
  0x90,0x90,0xF0,0x10,0x10,  # 4
  0xF0,0x80,0xF0,0x10,0xF0,  # 5
  0xF0,0x80,0xF0,0x90,0xF0,  # 6
  0xF0,0x10,0x20,0x40,0x40,  # 7
  0xF0,0x90,0xF0,0x90,0xF0,  # 8
  0xF0,0x90,0xF0,0x10,0xF0,  # 9
  0xF0,0x90,0xF0,0x90,0x90,  # A
  0xE0,0x90,0xE0,0x90,0xE0,  # B
  0xF0,0x80,0x80,0x80,0xF0,  # C
  0xE0,0x90,0x90,0x90,0xE0,  # D
  0xF0,0x80,0xF0,0x80,0xF0,  # E
  0xF0,0x80,0xF0,0x80,0x80   # F
]
memory[0x050:0x050 + len(fontset)] = fontset

def play_beep(frequency=440, duration=0.2, volume=1, sample_rate=44100):
    if not pygame.mixer.get_init():
        pygame.mixer.init(frequency=sample_rate, size=-16, channels=1)
    t = np.linspace(0, duration, int(sample_rate * duration), False)
    wave = np.sin(2 * np.pi * frequency * t)
    audio = (wave * 32767 * volume).astype(np.int16)
    sound = pygame.mixer.Sound(buffer=audio)
    sound.play()
    return sound

pygame.init()
screen = pygame.display.set_mode((WIDTH * SCALE, HEIGHT * SCALE))
pygame.display.set_caption("PyCHIP-8")
frame_surface = pygame.Surface((WIDTH, HEIGHT))
clock = pygame.time.Clock()

KEYMAP = {
    pygame.K_1: 0x1,
    pygame.K_2: 0x2,
    pygame.K_3: 0x3,
    pygame.K_4: 0xC,

    pygame.K_q: 0x4,
    pygame.K_w: 0x5,
    pygame.K_e: 0x6,
    pygame.K_r: 0xD,

    pygame.K_a: 0x7,
    pygame.K_s: 0x8,
    pygame.K_d: 0x9,
    pygame.K_f: 0xE,

    pygame.K_z: 0xA,
    pygame.K_x: 0x0,
    pygame.K_c: 0xB,
    pygame.K_v: 0xF,
}

print(" ------------------------------------------- ")
print("|                  pyCHIP-8                 |")
print("|   https://github.com/codeowais/pyCHIP-8   |")
print(" ------------------------------------------- ")
print("")
print(f"CPU_HZ: {CPU_HZ}Hz")
print(f"FPS: {FPS} fps")
print(f"ROM_QUIRKS: {bool(ROM_QUIRKS)}")
print(f"SCALE: {SCALE}x")
print(f"CRT_MODE: {bool(CRT_MODE)}")
print(f"Scanlines: {bool(scanlines)}")
print(f"Ghosting: {bool(ghosting)}")
print(f"ON Color: {str(config.get('colors', 'on_color').strip())}")
print(f"OFF Color: {str(config.get('colors', 'off_color').strip())}")
print("")

#-----------------------
#   Emulated Display       
#-----------------------
def draw_display():
    for y in range(HEIGHT):
        for x in range(WIDTH):
            color = on_color if display[y*WIDTH + x] else off_color
            frame_surface.set_at((x, y), color)
    scaled_surface = pygame.transform.scale(frame_surface, (WIDTH*SCALE, HEIGHT*SCALE))
    if scanlines:
        for y in range(0, HEIGHT*SCALE, 3):
            pygame.draw.line(screen, (0,0,0), (0,y), (WIDTH*SCALE,y), 1)
    if ghosting:
        scaled_surface.set_alpha(80)
    screen.blit(scaled_surface, (0, 0))
    pygame.display.flip()

fullscreen = False
def toggle_fullscreen():
    global screen, fullscreen
    fullscreen = not fullscreen
    flags = pygame.NOFRAME | pygame.FULLSCREEN if fullscreen else 0
    screen = pygame.display.set_mode(
        (WIDTH * SCALE, HEIGHT * SCALE),
        flags
    )

#----------------
#   CPU Cycle   
#----------------
def cpu_cycle():
    global pc, I, stackPointer, delayTimer, soundTimer, waiting_for_key, waiting_register, HEIGHT, WIDTH

    if waiting_for_key:
        return

    opcode = (memory[pc] << 8) | memory[pc + 1]
    pc += 2
    opcode_nibbles = [
        (opcode >> 12) & 0xF,
        (opcode >> 8) & 0xF,
        (opcode >> 4) & 0xF,
        opcode & 0xF
    ]

    def unopcode():
        print("Unknown opcode: "+hex(opcode))
        exit()

    match opcode_nibbles[0]:
        case 0x0:
            match opcode_nibbles[2:4]:
                case [0xE, 0x0]: #00E0: clears the screen
                    if verbose:
                        print(f"{opcode:04X}: Clearing the screen")
                    display[:] = bytearray(WIDTH*HEIGHT)
                case [0xE, 0xE]: #00EE: Returns from a subroutine
                    stackPointer -= 1
                    pc = stack[stackPointer]
                case _: #0NNN: Calls machine code routine
                    if verbose:
                        print(f"{opcode:04X}: Calling RCA 1082 Program at address "+str(opcode & 0x0FFF))
        case 0x1: #1NNN: Jumps to address NNN
            nnn = opcode & 0x0FFF
            if verbose:
                print(f"{opcode:04X}: Jumping pc to "+str(nnn))
            pc = nnn
        case 0x2: #2NNN: Calls subroutine at NNN
            stack[stackPointer] = pc
            stackPointer += 1
            nnn = opcode & 0xFFF
            if verbose:
                print(f"{opcode:04X}: calling subroutine at "+str(nnn))
            pc = nnn
        case 0x3: #3XNN: Skips the next instruction if VX equals NN
            x = opcode_nibbles[1]
            nn = opcode & 0x00FF
            if V[x] == nn:
                if verbose:
                    print(f"{opcode:04X}: Skipping next instruction: V["+str(x)+"] == "+str(nn))
                pc += 2
            else:
                if verbose:
                    print(f"{opcode:04X}: Not skipping next instruction: V["+str(x)+"] != "+str(nn))
        case 0x4: #4XNN: Skips the next instruction if VX does not equal NN
            x = opcode_nibbles[1]
            nn = opcode & 0x00FF
            if V[x] != nn:
                if verbose:
                    print(f"{opcode:04X}: Skipping next instruction: V["+str(x)+"] != "+str(nn))
                pc += 2
            else:
                if verbose:
                    print(f"{opcode:04X}: Not skipping next instruction: V["+str(x)+"] == "+str(nn))
        case 0x5: #5XY0: Skips the next instruction if VX equals VY
            x = opcode_nibbles[1]
            y = opcode_nibbles[2]
            if V[x] == V[y]:
                if verbose:
                    print(f"{opcode:04X}: Skipping next instruction: V["+str(x)+"] == V["+str(y)+"]")
                pc += 2
            else:
                if verbose:
                    print(f"{opcode:04X}: Not skipping next instruction: V["+str(x)+"] != V["+str(y)+"]")
        case 0x6: #6XNN: Sets VX to NN
            x = opcode_nibbles[1]
            nn = opcode & 0x00FF
            V[x] = nn
            if verbose:
                print(f"{opcode:04X}: Setting V["+str(x)+"] to "+str(nn)+" = "+str(V[x]))
        case 0x7: #7XNN: Adds NN to VX (carry flag is not changed)
            x = opcode_nibbles[1]
            nn = opcode & 0x00FF
            V[x] = (V[x] + nn) & 0xFF
            if verbose:
                print(f"{opcode:04X}: Adding "+str(nn)+" to V["+str(x)+"] = "+str(V[x]))
        case 0x8:
            x = opcode_nibbles[1]
            y = opcode_nibbles[2]
            match opcode_nibbles[3]:
                case 0x0: #8XY0: Sets VX to the value of VY
                    x = opcode_nibbles[1]
                    y = opcode_nibbles[2]
                    if verbose:
                        print(f"{opcode:04X}: Setting V["+str(x)+"] to V["+str(y)+"]")
                    V[x] = V[y]
                case 0x1: #8XY1: Sets VX to VX or VY (bitwise OR operation)
                    x = opcode_nibbles[1]
                    y = opcode_nibbles[2]
                    if verbose:
                        print(f"{opcode:04X}: Setting V["+str(x)+"] to V["+str(x)+"] | V["+str(y)+"]")
                    V[x] = V[x] | V[y]
                case 0x2: #8XY2: Sets VX to VX and VY (bitwise AND operation)
                    x = opcode_nibbles[1]
                    y = opcode_nibbles[2]
                    if verbose:
                        print(f"{opcode:04X}: Setting V["+str(x)+"] to V["+str(x)+"] & V["+str(y)+"]")
                    V[x] = V[x] & V[y]
                case 0x3: #8XY3: Sets VX to VX xor VY
                    x = opcode_nibbles[1]
                    y = opcode_nibbles[2]
                    if verbose:
                        print(f"{opcode:04X}: Setting V["+str(x)+"] to V["+str(x)+"] ^ V["+str(y)+"]")
                    V[x] = V[x] ^ V[y]
                case 0x4: #8XY4: Adds VY to VX. VF is set to 1 when there's an overflow, and to 0 when there is not
                    x = opcode_nibbles[1]
                    y = opcode_nibbles[2]
                    vx = V[x]
                    vy = V[y]
                    if verbose:
                        print(f"{opcode:04X}: Adding V["+str(y)+"] to V["+str(x)+"]")
                    total = vx + vy
                    V[x] = total & 0xFF
                    if (total > 0xFF):
                        if verbose:
                            print(f"{opcode:04X}: Setting V[F] to 1 because of an overflow")
                        V[0xF] = 1
                    else:
                        V[0xF] = 0
                case 0x5: #8XY5: VY is subtracted from VX. VF is set to 0 when there's an underflow, and 1 when there is not
                    x = opcode_nibbles[1]
                    y = opcode_nibbles[2]
                    vx = V[x]
                    vy = V[y]
                    if verbose:
                        print(f"{opcode:04X}: Subtracting V["+str(y)+"] from V["+str(x)+"]")
                    total = vx - vy
                    V[x] = total & 0xFF
                    if (vx >= vy):
                        V[0xF] = 1
                    else:
                        if verbose:
                            print(f"{opcode:04X}: Setting V[F] to 0 because of an underflow")
                        V[0xF] = 0
                case 0x6: #8XY6: Shifts VX to the right by 1, then stores the least significant bit of VX prior to the shift into VF
                    x = opcode_nibbles[1]
                    y = opcode_nibbles[2]
                    if ROM_QUIRKS:
                        value = V[y]
                    else:
                        value = V[x]
                    if verbose:
                        print(f"{opcode:04X}: V[F] set to "+str(0xF))
                        print(f"{opcode:04X}: Shifting V["+str(y)+"] right by 1")
                    V[x] = (value >> 1) & 0xFF
                    V[0xF] = value & 0x1
                case 0x7: #8XY7: Sets VX to VY minus VX. VF is set to 0 when there's an underflow, and 1 when there is not
                    x = opcode_nibbles[1]
                    y = opcode_nibbles[2]
                    vx = V[x]
                    vy = V[y]
                    if verbose:
                        print(f"{opcode:04X}: Subtracting V["+str(x)+"] from V["+str(y)+"]")
                    total = vy - vx
                    V[x] = total & 0xFF
                    if (vy >= vx):
                        V[0xF] = 1
                    else:
                        if verbose:
                            print(f"{opcode:04X}: Setting V[F] to 0 because of an underflow")
                        V[0xF] = 0
                case 0xE: #8XYE: Shifts VX to the left by 1, then sets VF to 1 if the most significant bit of VX prior to that shift was set, or to 0 if it was unset
                    x = opcode_nibbles[1]
                    y = opcode_nibbles[2]
                    if ROM_QUIRKS:
                        value = V[y]
                    else:
                        value = V[x]
                    if verbose:
                        print(f"{opcode:04X}: V[F] set to "+str(0xF))
                        print(f"{opcode:04X}: Shifting V["+str(y)+"] left by 1")
                    V[x] = (value << 1) & 0xFF
                    if value & 0x80:
                        V[0xF] = 1
                    else:
                        V[0xF] = 0
                case _:
                    print(f"Unknown 8XY opcode: {opcode:04X}")
        case 0x9: #9XY0: Skips the next instruction if VX does not equal VY
            x = opcode_nibbles[1]
            y = opcode_nibbles[2]
            if V[x] != V[y]:
                pc += 2
        case 0xA: #ANNN: Sets I to the address NNN
            nnn = opcode & 0x0FFF
            if verbose:
                print(f"{opcode:04X}: Setting I: "+str(I)+" to "+str(nnn))
            I = nnn
        case 0xB: #BNNN: Jumps to the address NNN plus V0
            nnn = opcode & 0x0FFF
            if verbose:
                print(f"{opcode:04X}: Jumping pc to "+str(nnn)+" + V["+str(V[0])+"]")
            pc = nnn + V[0]
        case 0xC: #CXNN: Sets VX to the result of a bitwise and operation on a random number and NN
            x = opcode_nibbles[1]
            nn = opcode & 0x00FF
            num = random.randint(0, 256)
            if verbose:
                print(f"{opcode:04X}: Setting V["+str(x)+"] to result of "+str(num)+" & "+str(nn)+" = "+str(V[x]))
            V[x] = num & nn
        case 0xD: #DXYN: Draws a sprite at coordinate (VX, VY) that has a width of 8 pixels and a height of N pixels
            x = V[opcode_nibbles[1]]
            y = V[opcode_nibbles[2]]
            height = opcode_nibbles[3]
            V[0xF] = 0
            for row in range(height):
                sprite = memory[I + row]
                py = (y + row) % HEIGHT
                for col in range(8):
                    if sprite & (0x80 >> col):
                        px = (x + col) % WIDTH

                        index = px + py * WIDTH
                        if display[index]:
                            V[0xF] = 1
                        display[index] ^= 1
        case 0xE:
            match opcode_nibbles[2:4]:
                case [0x9, 0xE]: #EX9E: Skips the next instruction if the key stored in VX (only consider the lowest nibble) is pressed
                    x = opcode_nibbles[1]
                    key = V[x] & 0xF
                    if keys[key]:
                        if verbose:
                            print(f"{opcode:04X}: Skipping next instruction: Key "+hex(key)+" is pressed")
                        pc += 2
                case [0xA, 0x1]: #EXA1: Skips the next instruction if the key stored in VX (only consider the lowest nibble) is not pressed
                    x = opcode_nibbles[1]
                    key = V[x] & 0xF
                    if not keys[key]:
                        if verbose:
                            print(f"{opcode:04X}: Skipping next instruction: Key "+hex(key)+" is not pressed")
                        pc += 2
                case _:
                    print(f"Unknown EX opcode: {opcode:04X}")
        case 0xF:
            match opcode_nibbles[2:4]:
                case [0x0, 0x7]: #FX07: Sets VX to the value of the delay timer
                    x = opcode_nibbles[1]
                    if verbose:
                        print(f"{opcode:04X}: Set V["+str(x)+"] to delay timer: "+str(delayTimer))
                    V[x] = delayTimer
                case [0x0, 0xA]: #FX0A: A key press is awaited, and then stored in VX (blocking operation, all instruction halted until next key event, delay and sound timers should continue processing)
                    x = opcode_nibbles[1]
                    waiting_for_key = True
                    waiting_register = x
                    if verbose:
                        print(f"{opcode:04X}: Waiting for key press")
                    pc -= 2
                case [0x1, 0x5]: #FX15: Sets the delay timer to VX
                    x = opcode_nibbles[1]
                    if verbose:
                        print(f"{opcode:04X}: Set delay timer to V["+str(x)+"]")
                    delayTimer = V[x]
                case [0x1, 0x8]: #FX18: Sets the sound timer to VX
                    x = opcode_nibbles[1]
                    if verbose:
                        print(f"{opcode:04X}: Set sound timer to V["+str(x)+"]")
                    soundTimer = V[x]
                case [0x1, 0xE]: #FX1E: Adds VX to I, VF is not affected
                    x = opcode_nibbles[1]
                    if verbose:
                        print(f"{opcode:04X}: Adding V["+str(x)+"] to I")
                    I = (I + V[x]) & 0xFFF
                case [0x2, 0x9]: #FX29: Sets I to the location of the sprite for the character in VX (only consider the lowest nibble). Characters 0-F (in hexadecimal) are represented by a 4x5 font
                    x = opcode_nibbles[1]
                    if verbose:
                        print(f"{opcode:04X}: Setting I to Character V["+str(x)+"] at offset "+hex(I))
                    I = 0x050 + (V[x] & 0xF) * 5
                case [0x3, 0x3]: #FX33: Stores the binary-coded decimal representation of VX, with the hundreds digit in memory at location in I, the tens digit at location I+1, and the ones digit at location I+2.
                    x = vx = V[opcode_nibbles[1]]
                    hundreds = (x - (x % 100)) // 100
                    x -= hundreds * 100
                    tens = (x - (x % 10)) // 10
                    x -= tens * 10
                    ones = x
                    if verbose:
                        print(f"{opcode:04X}: Storing binary-coded Decimal V["+str(opcode_nibbles[1])+"] = "+str(vx)+" as {"+str(hundreds)+", "+str(tens)+", "+str(ones)+"}")
                    memory[I] = hundreds
                    memory[I+1] = tens
                    memory[I+2] = ones
                case [0x5, 0x5]: #FX55: Stores from V0 to VX (including VX) in memory, starting at address I. The offset from I is increased by 1 for each value written, but I itself is left unmodified
                    x = opcode_nibbles[1]
                    for i in range(x+1):
                        memory[I + i] = V[i]
                    if verbose:
                        print(f"{opcode:04X}: Copying V[0] to V["+str(x)+"] into memory")
                case [0x6, 0x5]: #FX65: Fills from V0 to VX (including VX) with values from memory, starting at address I. The offset from I is increased by 1 for each value read, but I itself is left unmodified
                    x = opcode_nibbles[1]
                    for i in range(x+1):
                        V[i] = memory[I + i]
                    if verbose:
                        print(f"{opcode:04X}: Setting V[0] to V["+str(x)+"] to values of memory")
                case _:
                    print(f"Unknown FX opcode: {opcode:04X}")

#-----------------
#   ROM Loading   
# ----------------
try:
    print(f"Opening ROM at '{rom_path}'")
    with open(rom_path, "rb") as f:
        rom = f.read()
        print("ROM found, loading game to memory")
except FileNotFoundError:
    print("ERROR: ROM not found")
    print("")
    print(" ------------------------------------------- ")
    exit()
memory[0x200:0x200+len(rom)] = rom
print("ROM Loaded to memory. Booting ROM...")
if not verbose:
    print("(Enable 'verbose' in config.ini to see memory execution)")
print("")
print(" ------------------------------------------- ")
if verbose:
    print("")

#----------------
#   Main Loop   
#----------------
run = True
while run:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            run = False
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_SPACE:
                toggle_fullscreen()
            elif event.key == pygame.K_ESCAPE:
                exit()
            elif event.key in KEYMAP:
                keys[KEYMAP[event.key]] = 1
                if waiting_for_key:
                    V[waiting_register] = KEYMAP[event.key]
                    waiting_for_key = False
                    pc += 2
        elif event.type == pygame.KEYUP:
            if event.key in KEYMAP:
                keys[KEYMAP[event.key]] = 0

    for i in range(CYCLES_PER_FRAME):
        cpu_cycle()

    if delayTimer > 0:
        delayTimer -= 1
    if soundTimer > 0:
        while soundTimer != 0:
            play_beep()
            soundTimer -= 1
    draw_display()
    clock.tick(FPS)