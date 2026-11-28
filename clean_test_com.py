"""
clean_test_com.py -- Robust tester for COM port
Flushes garbage boot bytes before sending commands.
"""
import time
import argparse
from board_link import Board

def test_port(port, baud=921600):
    print(f"Connecting to {port} at {baud}...")
    b = Board(port, baud=baud)
    try:
        # Clear any power-on junk
        time.sleep(0.3)
        b.ser.reset_input_buffer()
        b.ser.reset_output_buffer()
        
        # Send a couple of newlines to clear any half-received command
        b.ser.write(b"\n\n")
        time.sleep(0.1)
        b.ser.reset_input_buffer()

        # Ping
        res = b.ping()
        print(f"PING response: {res}")
        info = b.info()
        print(f"INFO: {info}")
        return True
    except Exception as e:
        print(f"Failed: {e}")
        return False
    finally:
        b.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", default="COM14")
    parser.add_argument("--baud", type=int, default=921600)
    args = parser.parse_args()
    test_port(args.port, args.baud)
