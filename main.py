import asyncio
from bleak import BleakClient, BleakScanner
from Crypto.Cipher import AES
from pynput.keyboard import Controller, Key

#FROM gan-cube-definition.ts
GAN_GEN2_SERVICE = "00000010-0000-fff7-fff6-fff5fff4fff0";
GAN_GEN2_STATE_CHARACTERISTIC = "0000fff6-0000-1000-8000-00805f9b34fb"
GAN_GEN2_COMMAND_CHARACTERISTIC = "0000fff6-0000-1000-8000-00805f9b34fb"

keyboard = Controller()
modifier = None
shift_modifier = False


BASE_KEY = [
    0x01, 0x02, 0x42, 0x28, 0x31, 0x91, 0x16, 0x07,
    0x20, 0x05, 0x18, 0x54, 0x42, 0x11, 0x12, 0x53
]

BASE_IV = [
    0x11, 0x03, 0x32, 0x28, 0x21, 0x01, 0x76, 0x27,
    0x20, 0x95, 0x78, 0x14, 0x32, 0x12, 0x02, 0x43
]

MAC = "0C:3D:5E:BE:B7:7A"


def build_key_iv(mac):
    mac_bytes = bytes.fromhex(mac.replace(":", ""))
    salt = mac_bytes[::-1]

    key = bytearray(BASE_KEY)
    iv = bytearray(BASE_IV)

    for i in range(6):
        key[i] = (key[i] + salt[i]) % 0xFF
        iv[i] = (iv[i] + salt[i]) % 0xFF

    return bytes(key), bytes(iv)


def decrypt_gen2(data, key, iv):
    buf = bytearray(data)

    def decrypt_chunk(offset):
        cipher = AES.new(key, AES.MODE_CBC, iv)
        block = cipher.decrypt(bytes(buf[offset:offset + 16]))
        buf[offset:offset + 16] = block

    if len(buf) > 16:
        decrypt_chunk(len(buf) - 16)

    decrypt_chunk(0)

    return bytes(buf)


FACE_MAP = {
    0x02: "U",
    0x42: "U'",
    0x20: "R",
    0x60: "R'",
    0x08: "F",
    0x48: "F'",
    0x01: "D",
    0x41: "D'",
    0x10: "L",
    0x50: "L'",
    0x04: "B",
    0x44: "B'",
}


move_counter = 0


def decode_move(packet):

    # Bytes 8..9 enthalten das Move-Bitfeld
    value = packet[8]

    face = FACE_MAP.get(value)

    if face is None:
        return f"UNKNOWN(0x{value:02X})"

    return face


def make_handler(key, iv):

    global move_counter
    global modifier
    global shift_modifier

    def handler(_, data):

        global move_counter
        global modifier
        global shift_modifier

        dec = decrypt_gen2(bytes(data), key, iv)

        if dec[0] != 0x01:
            return

        move_counter += 1

        move = decode_move(dec)

        serial = int.from_bytes(dec[6:8], "little")

        #print()
        #print("-" * 60)
        #print(f"MOVE #{move_counter:3}", " => ", move)
        #print("-" * 60)
        #print("RAW :", dec.hex())
        #print("SERIAL:", serial)
        #print("MOVE :", move)

        key_map_unmodified = {
            "R": Key.backspace, "R'": 'e',
            "D": 't', "D'": 'a',
            "L'": 'o', "L": 'i',
            "F": 'p', "F'": 'y',
            "B'": 'l', "B": Key.caps_lock
        }

        key_map_u = {
            "U": Key.space, "U'": 's',
            "R": 'r', "R'": 'h',
            "D": 'm', "D'": 'd',
            "L'": 'c', "L": 'u',
            "F": '\'', "F'": 'w',
            "B": '?', "B'": "k"
        }

        key_map_u_prime = {
            "U'": 'n', "U": Key.enter,
            "R": 'f', "R'": 'g',
            "D": 'b', "D'": 'j',
            "L'": 'v', "L": 'z',
            "F": '.', "F'": ',',
            "B": 'x', "B'": 'q'
        }

        key_map_number_modifier = {
            "R": '1', "R'": '2',
            "D": '3', "D'": '4',
            "L'": '5', "L": '6',
            "F": '7', "F'": '8',
            "B'": '9', "B": '0'
        }

        if modifier == "N":
            if move in key_map_number_modifier:
                target_key = key_map_number_modifier[move]
                modifier = None
        elif modifier is None:
            if move in key_map_unmodified:
                target_key = key_map_unmodified[move]
                if move == "B":
                    if shift_modifier:
                        if modifier == "N":
                            modifier = None
                            shift_modifier = True
                        elif modifier is None:
                            modifier = "N"
                            shift_modifier = False
                    shift_modifier = not shift_modifier
            else:
                modifier = move
        elif modifier == "U":
            modifier = None
            target_key = key_map_u[move]

        elif modifier == "U'":
            target_key = key_map_u_prime[move]
            modifier = None
        if modifier is None:
            keyboard.press(target_key)
            keyboard.release(target_key)
            if shift_modifier and move != "B":
                keyboard.press(Key.caps_lock)
                keyboard.release(Key.caps_lock)
                shift_modifier = False

    return handler


async def main():

    #cls
    print("\033[H\033[2J", end="")
    print()
    print("Searching GAN Cube...")

    devices = await BleakScanner.discover()

    cube = None

    for d in devices:
        if d.name and "GAN" in d.name:
            cube = d
            break

    if cube is None:
        print("No GAN Cube found")
        return

    print("Found:", cube.name)

    key, iv = build_key_iv(MAC)

    async with BleakClient(cube.address) as client:

        print("Connected")
        print()
        print("Turn your puzzle ...")
        print()

        await client.start_notify(
            GAN_GEN2_STATE_CHARACTERISTIC,
            make_handler(key, iv)
        )

        while True:
            await asyncio.sleep(1)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nCancelled")
