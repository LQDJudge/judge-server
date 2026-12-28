import time

command, data = input().split(' ')

# The two phases wait in sequence. Wall time exceeds 2.5s but CPU usage stays small.
time.sleep(1.5)

if command == "ENCODE":
    print("lets_pretend_this_is_a_ciphertext_" + data)
else:
    print(data[34:])
