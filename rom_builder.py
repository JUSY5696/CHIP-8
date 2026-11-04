def build_sample_rom():
    rom = bytearray([
        0x00, 0xE0,
        0x65, 0x00,
        0xF0, 0x0A,
        0x61, 0x05,
        0xF1, 0x18,
        0x95, 0x00,
        0x12, 0x04,
        0x00, 0xE0,
        0xF0, 0x29,
        0x63, 0x00,
        0x64, 0x00,
        0xD3, 0x45,
        0x85, 0x00,
        0x12, 0x04
    ])
    return rom

def formatName(name):
    name = str(name).strip().lower().replace(" ", "_")
    
    if name.endswith(".ch8"):
        return name
    return f"{name}.ch8"

def save_rom(rom, filename):
    rom = bytes(rom)
    max_size = 4096 - 0x200

    if len(rom) > max_size:
        raise ValueError("ROM is too large!")
    
    filename = formatName(filename)

    with open(filename, "wb") as f:
        f.write(rom)

    print(f"ROM saved: {filename}")
    return filename

def main():
    rom = build_sample_rom()
    filename = input("File Name: ")
    save_rom(rom, filename)

if __name__ == "__main__":
    main()