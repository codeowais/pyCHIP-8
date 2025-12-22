### pyCHIP-8
A CHIP-8 emulator written in Python

![banner](assets/banner.png)

![opcode](assets/opcode.png)

---
### Usage
```
python chip.py
```

---
### Config options


CPU_HZ = Sets the CPU Clock speed of the emulated machine

FPS = Sets the FPS of the machine. Prefered to keep it at 60

SCALE = Integer governor for scaling the image quality of the output

scanlines = Enables CRT-like scanlines

ghosting = Simulates CRT-style ghosting effect

CRT_MODE = Macro option to automatically switch on both scanlines and ghosting

verbose = [Advanced] Outputs detailed logs in the terminal about the opcode execution in real-time

rom_path = the path to the .ch8 ROM file

on_color = hex/rgb color value for the DISPLAY_ON command

off_color = hex/rgb color value for the DISPLAY_OFF command
