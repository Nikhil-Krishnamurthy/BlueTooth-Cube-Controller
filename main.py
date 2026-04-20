import asyncio

from bleak import BleakClient, BleakScanner
from pynput.keyboard import Controller, Key

# --- SETTINGS ---
CUBE_ADDRESS = "E7:A1:D1:4A:7C:48"
CUBE_NAME = "RubiksX_5E4EC1"
TX_CHAR_UUID = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"

keyboard = Controller()

# Track which keys are currently "held down"
# Format: {'u': False, 'i': False, ...}
key_states = {}
modifier = None
shift_modifier = False
def handle_rx(characteristic, data: bytearray):
    global modifier
    global shift_modifier

    if len(data) < 4:
        return

    # Standard mapping for GoCube/ConnectedX protocol
    move_val = data[3]
    moves = ["B", "B'", "F", "F'", "U", "U'", "D", "D'", "R", "R'", "L", "L'"]

    if move_val < len(moves):
        move = moves[move_val]

        #Your specific key mapping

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

        elif modifier == "U'" :
            target_key = key_map_u_prime[move]
            modifier = None
        if modifier is None:
            keyboard.press(target_key)
            keyboard.release(target_key)
            if shift_modifier and move != "B":
                keyboard.press(Key.caps_lock)
                keyboard.release(Key.caps_lock)
                shift_modifier = False

async def main():
    print(f"Connecting to cube at {CUBE_NAME}...")
    # Try to find the device
    #device = await BleakScanner.find_device_by_address(CUBE_ADDRESS, timeout=10.0)
    device = await BleakScanner.find_device_by_name(CUBE_NAME, timeout=10)

    if not device:
        print("Cube not found. Make sure it's flashing red (twisted) and phone Bluetooth is off!")
        return

    async with BleakClient(device) as client:
        print(f"Connected to {device.name}!")
        await client.start_notify(TX_CHAR_UUID, handle_rx)
        print("Bridge is ACTIVE. Press Ctrl+C to stop.")

        while True:
            await asyncio.sleep(1)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        # Emergency release of all keys on exit
        print("\nStopping and releasing all keys...")
        for key, is_pressed in key_states.items():
            if is_pressed:
                keyboard.release(key)