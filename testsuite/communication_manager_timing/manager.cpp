#include <cstdio>

int main(int argc, char** argv) {
    if (argc != 3) return 1;
    FILE* to_user = fopen(argv[2], "w");
    FILE* from_user = fopen(argv[1], "r");
    if (!to_user || !from_user) return 1;

    int answer = fgetc(from_user);
    if (answer == 's') {
        while (true) {
            asm volatile("");
        }
    }
    puts(answer == 'y' ? "1" : "0");
}
