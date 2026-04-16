import asyncio
from bleak import BleakClient, BleakScanner
from pynput.keyboard import Controller

# --- SETTINGS ---
CUBE_ADDRESS = "E7:A1:D1:4A:7C:48"
TX_CHAR_UUID = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"

keyboard = Controller()

# Track which keys are currently "held down"
# Format: {'u': False, 'i': False, ...}
key_states = {}


def handle_rx(characteristic, data: bytearray):
    if len(data) < 4:
        return

    # Standard mapping for GoCube/ConnectedX protocol
    move_val = data[3]
    moves = ["B", "B'", "F", "F'", "U", "U'", "D", "D'", "R", "R'", "L", "L'"]

    if move_val < len(moves):
        move = moves[move_val]

        # Your specific key mapping
        key_map = {
            "U": 'u', "U'": 'i',
            "D": 'a', "D'": 's',  # Changed D' to 's' so it doesn't conflict with R'
            "R": 'w', "R'": 'd',
            "L": 'g', "L'": 'h',
            "F": 'v', "F'": 'b',
            "B": 'j', "B'": 'k'
        }

        if move in key_map:
            target_key = key_map[move]

            # Initialize state if not already in dictionary
            if target_key not in key_states:
                key_states[target_key] = False

            # --- TOGGLE LOGIC ---
            if not key_states[target_key]:
                # If key is UP, press it DOWN
                print(f"Cube Move: {move} -> [HOLDING {target_key}]")
                keyboard.press(target_key)
                key_states[target_key] = True
            else:
                # If key is DOWN, RELEASE it
                print(f"Cube Move: {move} -> [RELEASING {target_key}]")
                keyboard.release(target_key)
                key_states[target_key] = False


async def main():
    print(f"Connecting to cube at {CUBE_ADDRESS}...")

    # Try to find the device
    device = await BleakScanner.find_device_by_address(CUBE_ADDRESS, timeout=10.0)

    if not device:
        print("Cube not found. Make sure it's flashing red (twisted) and phone Bluetooth is off!")
        return

    async with BleakClient(device) as client:
        print(f"Connected to {device.name}!")
        await client.start_notify(TX_CHAR_UUID, handle_rx)
        print("Bridge is ACTIVE (Toggle Mode). Press Ctrl+C to stop.")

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