import time
import pygame
import random
import array
import os

class Chip8Error(Exception) :
    pass

class CHIP_8() :
    def __init__(self) : 
        self.memory = [0x00]*4096 #memory(ram), each data representing 8-bit(1byte), total 4kilobytes
        self.v = [0x00]*16 #register, 8-bit V0-VF
        self.pc = 0x200 #program counter, points at the current instruction in memory
        self.i = 0x0000 #index register(16-bit) ,points at locations in memory
        self.stack = []#pop, append #16-bit addresses, used to call subroutines/functions and return from them
        self.display = [0] * (64*32)
        self.stackLimit = 16
        self.opcode = 0x0000
        self.last_trace = None

        self.font = [0xF0, 0x90, 0x90, 0x90, 0xF0,
                     0x20, 0x60, 0x20, 0x20, 0x70,
                     0xF0, 0x10, 0xF0, 0x80, 0xF0,
                     0xF0, 0x10, 0xF0, 0x10, 0xF0,
                     0x90, 0x90, 0xF0, 0x10, 0x10,
                     0xF0, 0x80, 0xF0, 0x10, 0xF0,
                     0xF0, 0x80, 0xF0, 0x90, 0xF0,
                     0xF0, 0x10, 0x20, 0x40, 0x40,
                     0xF0, 0x90, 0xF0, 0x90, 0xF0,
                     0xF0, 0x90, 0xF0, 0x10, 0xF0,
                     0xF0, 0x90, 0xF0, 0x90, 0x90,
                     0xE0, 0x90, 0xE0, 0x90, 0xE0,
                     0xF0, 0x80, 0x80, 0x80, 0xF0,
                     0xE0, 0x90, 0x90, 0x90, 0xE0,
                     0xF0, 0x80, 0xF0, 0x80, 0xF0,
                     0xF0, 0x80, 0xF0, 0x80, 0x80]
        self.keyDict = {pygame.K_1: 0x1, pygame.K_2: 0x2, pygame.K_3: 0x3, pygame.K_4: 0xC,
                        pygame.K_q: 0x4, pygame.K_w: 0x5, pygame.K_e: 0x6, pygame.K_r: 0xD,
                        pygame.K_a: 0x7, pygame.K_s: 0x8, pygame.K_d: 0x9, pygame.K_f: 0xE,
                        pygame.K_z: 0xA, pygame.K_x: 0x0, pygame.K_c: 0xB, pygame.K_v: 0xF}
        self.chip8_key = []

        self.delayTimer = 0x00 #decremented at a rate of 60hz
        self.soundTimer = 0x00

        #Compatibility Settings
        self.shiftMode = False #Set VX to the value of VY
        self.jumpMode = False #BNNN: It will jump to the address XNN, plus the value in the register VX. So the instruction B220 will jump to address 220 plus the value in the register V2
        self.modernStore = True #The original CHIP-8 interpreter for the COSMAC VIP actually incremented the I register while it worked. Each time it stored or loaded one register, it incremented I. After the instruction was finished, I would end up being set to the new value I + X + 1.However, modern interpreters (starting with CHIP48 and SUPER-CHIP in the early 90s) used a temporary variable for indexing, so when the instruction was finished, I would still hold the same value as it did before.
        self.vfReset = False #Original CSMAC VIP behavior : reset VF to 0 after executing 8XY1, 8XY2, 8XY3
        self.Amiga = False #Fx1E overflow vf = 1
        
        self.inst_per_sec = 700
        self.tpc = 1.0 / self.inst_per_sec
        self.timer_period = 1.0 / 60

        self.last_time = time.perf_counter()
        self.inst_accum = 0.0
        self.timer_accum = 0.0
        self.max_dt = 0.1
        self.draw_flag = True
        
        #display settings
        self.scale = 16
        self.width = 64 * self.scale
        self.height = 32 * self.scale
        self.dispColor = (51, 255, 51) #51, 255, 51 - Green, #255, 204, 0 - Light Amber, 255, 176, 0 - Dark Amber, 254, 93, 0 - Reddish Amber

        self.running = True
    
        pygame.init()

        pygame.mixer.init(size=-8)

        self.clock = pygame.time.Clock()

        sample_rate = 44100
        duration = 0.1
        n_samples = int(sample_rate * duration)
        buf = [127 if (i // 50) % 2 == 0 else -127 for i in range(n_samples)]
        sample_data = array.array('b', buf)
        self.beep_sound = pygame.mixer.Sound(sample_data)
        self.beep_sound.set_volume(0.2)
        self.beeping = False

        self.screen = pygame.display.set_mode((self.width, self.height))
        pygame.display.set_caption("CHIP-8 Emulator")

        for i in range(len(self.font)) :
            self.memory[i] = self.font[i]
    
    def update_timers(self) :
        now = time.perf_counter()
        dt = min(now - self.last_time, self.max_dt)
        self.last_time = now

        self.inst_accum += dt
        while self.inst_accum >= self.tpc :
            self.run()
            self.inst_accum -= self.tpc

        self.timer_accum += dt
        ticked = False
        while self.timer_accum >= self.timer_period : 
            if self.delayTimer > 0 :
                self.delayTimer -= 1

            if self.soundTimer > 0 :
                self.soundTimer -= 1
                if self.soundTimer == 0 and self.beeping :
                    self.beep_sound.stop()
                    self.beeping = False

            self.timer_accum -= self.timer_period
            ticked = True

        if ticked and self.draw_flag :
            self.disp()
            self.draw_flag = False
    
    def interpret_key(self) :
        for event in pygame.event.get() :
            if event.type == pygame.QUIT : 
                self.running = False
            if event.type in (pygame.KEYDOWN, pygame.KEYUP) :
                bruh = self.keyDict.get(event.key)
                if bruh is not None :
                    if event.type == pygame.KEYDOWN :
                        if bruh not in self.chip8_key :
                            self.chip8_key.append(bruh)
                    elif bruh in self.chip8_key :
                        self.chip8_key.remove(bruh)

    def disp(self) :
        self.screen.fill((0,0,0))
        for i, pix in enumerate(self.display) :
            if pix == 1 :
                x = (i % 64) * self.scale
                y = (i // 64) * self.scale

                pygame.draw.rect(self.screen, self.dispColor, (x, y, self.scale, self.scale))
        
        pygame.display.flip()

    def fetch(self) :
        h_byte = self.memory[(self.pc)]
        l_byte = self.memory[(self.pc + 1)]

        self.opcode = h_byte << 8 | l_byte

        self.pc += 2
    
    def decute(self) :
        op = (self.opcode & 0xF000) >> 12
        x = (self.opcode & 0x0F00) >> 8
        y = (self.opcode & 0x00F0) >> 4
        n = self.opcode & 0x000F
        nn = self.opcode & 0x00FF
        nnn = self.opcode & 0x0FFF #mem addr
        
        match op :
            case 0x0 :
                match nn :
                    case 0xE0 :
                        self.display = [0]*(32*64)
                        self.draw_flag = True
                    case 0xEE :
                        if not self.stack :
                            raise Chip8Error("Stack Underflow!")
                        self.pc = self.stack.pop()
            case 0x1 :
                self.pc = nnn
            case 0x2 :
                if len(self.stack) >= self.stackLimit :
                    raise Chip8Error("Stack Overflow!")
                self.stack.append(self.pc)
                self.pc = nnn
            case 0x3 :
                if self.v[x] == nn :
                    self.pc += 2
            case 0x4 :
                if self.v[x] != nn :
                    self.pc += 2
            case 0x5 :
                if self.v[x] == self.v[y] :
                    self.pc += 2
            case 0x6 :
                self.v[x] = nn
            case 0x7 : 
                self.v[x] = (self.v[x] + nn)&0xFF
            case 0x8 :
                match n :
                    case 0x0 :
                        self.v[x] = self.v[y]
                    case 0x1 :
                        self.v[x] = self.v[x] | self.v[y]
                        self.v[0x0F] = 0 if self.vfReset else self.v[0x0F]
                    case 0x2 :
                        self.v[x] = self.v[x] & self.v[y]
                        self.v[0x0F] = 0 if self.vfReset else self.v[0x0F]
                    case 0x3 :
                        self.v[x] = self.v[x] ^ self.v[y]
                        self.v[0x0F] = 0 if self.vfReset else self.v[0x0F]
                    case 0x4 : 
                        total = self.v[x] + self.v[y]
                        self.v[x] = total & 0xFF
                        self.v[0x0F] = 1 if total > 255 else 0
                    case 0x5 :
                        sub = self.v[x] - self.v[y]
                        flag = 1 if sub >= 0 else 0
                        self.v[x] = sub & 0xFF
                        self.v[0x0F] = flag  # Apply flag last!
                    case 0x6 :
                        if self.shiftMode :
                            self.v[x] = self.v[y]
                        flag = self.v[x] & 0x01
                        self.v[x] >>= 1
                        self.v[0x0F] = flag
                    case 0x7 :
                        sub = self.v[y] - self.v[x]
                        flag = 1 if sub >= 0 else 0
                        self.v[x] = sub & 0xFF
                        self.v[0x0F] = flag
                    case 0xE :
                        if self.shiftMode :
                            self.v[x] = self.v[y]
                        flag = (self.v[x] >> 7) & 0x01
                        self.v[x] = (self.v[x] << 1) & 0xFF
                        self.v[0x0F] = flag
            case 0x9 :
                if self.v[x] != self.v[y] :
                    self.pc += 2
            case 0xA :
                self.i = nnn
            case 0xB :
                if self.jumpMode :
                    self.pc = nnn + self.v[x]
                else :
                    self.pc = nnn + self.v[0]
            case 0xC :
                self.v[x] = random.randint(0, 255) & nn
            case 0xD :
                x_start = self.v[x] % 64
                y_start = self.v[y] % 32
                self.v[0xF] = 0
                for row in range(n) :
                    sprite_byte = self.memory[(self.i + row)]
                    curr_y = y_start + row
                    if curr_y >= 32 :
                        break
                    for col in range(8) :
                        curr_x = x_start + col
                        if curr_x >= 64 :
                            break
                        if(sprite_byte & (0x80 >> col)) != 0 :
                            disp_index = curr_x + curr_y * 64
                            if self.display[disp_index] == 1 :
                                self.v[0x0F] = 1
                                self.display[disp_index] = 0
                            else :
                                self.display[disp_index] = 1
                self.draw_flag = True
            case 0xE : 
                match nn :
                    case 0x9E :
                        if self.v[x] & 0x0F in self.chip8_key :
                            self.pc += 2
                            
                    case 0xA1 :
                        if self.v[x] & 0x0F not in self.chip8_key :
                            self.pc += 2                          
            case 0xF :
                match nn :
                    case 0x07 :
                        self.v[x] = self.delayTimer
                    case 0x15 :
                        self.delayTimer = self.v[x]
                    case 0x18 :
                        self.soundTimer = self.v[x]
                        if self.soundTimer > 0 and not self.beeping :
                            self.beep_sound.play(-1)
                            self.beeping = True
                        elif self.soundTimer == 0 and self.beeping :
                            self.beep_sound.stop()
                            self.beeping = False
                    case 0x1E :
                        total = self.i + self.v[x]
                        if self.Amiga :
                            self.v[0x0F] = 1 if total > 0x0FFF else 0
                        self.i = total & 0xFFFF
                    case 0x0A :
                        if self.chip8_key :
                            self.v[x] = self.chip8_key[0]
                        else :
                            self.pc -= 2
                    case 0x29 :
                        self.i = (self.v[x] & 0x0F)*5
                    case 0x33 :
                        self.memory[(self.i)] = self.v[x] // 100
                        self.memory[(self.i + 1)] = (self.v[x] //10) % 10
                        self.memory[(self.i + 2)] = self.v[x] % 10
                    case 0x55 :
                        for i in range(x + 1) :
                            self.memory[(self.i + i)] = self.v[i]
                        if not self.modernStore :
                            self.i += x + 1
                    case 0x65 :
                        for i in range(x + 1) :
                            self.v[i] = self.memory[(self.i + i)]
                        if not self.modernStore :
                            self.i += x + 1

    def run(self) :
        pc_before = self.pc
        v_before = self.v.copy()
        i_before = self.i
        stack_before = self.stack.copy()
        memory_before = self.memory.copy()
        delay_before = self.delayTimer
        sound_before = self.soundTimer

        try:
            self.fetch()
            current_opcode = self.opcode
            self.decute()

        except IndexError:
            raise Chip8Error(
                f"Invalid Memory Access! "
                f"PC=0x{self.pc:03X}, "
                f"opcode=0x{self.opcode:04X}, "
                f"I=0x{self.i:04X}"
            ) from None

        register_changes = {}

        for index in range(16):
            if v_before[index] != self.v[index]:
                register_changes[f"V{index:X}"] = {
                    "before": v_before[index],
                    "after": self.v[index]
                }

        memory_changes = []

        for address in range(4096):
            if memory_before[address] != self.memory[address]:
                memory_changes.append({
                    "address": address,
                    "before": memory_before[address],
                    "after": self.memory[address]
                })

        self.last_trace = {
            "pc_before": pc_before,
            "opcode": current_opcode,
            "pc_after": self.pc,
            "i_before": i_before,
            "i_after": self.i,
            "register_changes": register_changes,
            "stack_before": stack_before,
            "stack_after": self.stack.copy(),
            "memory_changes": memory_changes,
            "delay_before": delay_before,
            "delay_after": self.delayTimer,
            "sound_before": sound_before,
            "sound_after": self.soundTimer
        }
        return self.last_trace

    def step(self) :
        return self.run()

    def load_bytes(self, data) :
        data = bytes(data)
        max_size = len(self.memory) - 0x200
        if len(data) > max_size :
            raise ValueError(f"ROM is too large! ({len(data)} bytes)")

        self.memory[0x200:] = [0x00] * max_size #reset ram
        self.memory[0x200:0x200 + len(data)] = data #load rom to ram

        self.v[0x00] * 16 #initialize cpu
        self.pc = 0x200
        self.i = 0x0000
        self.opcode = 0x0000
        self.stack.clear()
        self.display = [0] * (64 * 32)
        self.delayTimer = 0
        self.soundTimer = 0
        self.chip8_key.clear()
        self.draw_flag = True

        print("ROM loaded from bytes!")

    def load(self, filename) :
        with open(filename, "rb") as rom :
            buff = rom.read()
        self.load_bytes(buff)

def select_rom() :
    f_dir = input("Paste your .ch8 rom directory here (Defaults to default directory if not specified): ")
    f_dir = os.path.expanduser(f_dir.strip().strip("'\""))

    if not f_dir :
        print("No directory specified. Returning to default directory.")
        f_dir = 'CH8Binaries'

    try :
        files = [f for f in os.listdir(f_dir) if f.endswith('.ch8')]
    except OSError as e :
        print(f"Cannot open directory '{f_dir}': {e}")
        return None

    if not files :
        print("No .ch8 files found in the directory!")
        return None

    print("\n--- CHIP-8 ROM Selector ---")
    for i, filename in enumerate(files) :
        print(f"[{i}] {filename}")

    while True :
        try :
            choice = int(input("\nSelect a ROM number to load : "))
            if 0 <= choice < len(files) :
                return os.path.join(f_dir, files[choice])
            print("Invalid selection. Try again.")
        except ValueError :
            print("Please enter a valid number.")

def main() :
    selected_file = select_rom()

    if not selected_file :
        return

    CPU = CHIP_8()
    try :
        CPU.load(selected_file)
        while CPU.running :
            CPU.interpret_key()
            CPU.update_timers()
            CPU.clock.tick(1000)
    except (OSError, ValueError) as e :
        print(f"ROM load failed : {e}")
    except Chip8Error as e :
        print(f"Emulation error : {e}")
    finally :
        pygame.quit()

if __name__ == "__main__" :
    main()