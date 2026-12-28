import time

# Each process fits the 2.5s CPU limit alone. Together they exceed it.
deadline = time.process_time() + 1.5
while time.process_time() < deadline:
    pass

command, data = input().split(' ')
if command == "ENCODE":
    print("lets_pretend_this_is_a_ciphertext_" + data)
else:
    print(data[34:])
