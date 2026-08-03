import random


def play_round():
    answer = random.randint(1, 100)
    attempts = 0

    print("1～100の間の数字を当ててください。")

    while True:
        guess_input = input("数字を入力してください: ")

        if not guess_input.isdigit():
            print("有効な数字を入力してください。")
            continue

        guess = int(guess_input)
        attempts += 1

        if guess < 1 or guess > 100:
            print("1～100の範囲で入力してください。")
        elif guess < answer:
            print("もっと大きい数字です。")
        elif guess > answer:
            print("もっと小さい数字です。")
        else:
            print(f"正解です！ {attempts}回目で当てました。")
            break


def main():
    print("数当てゲームを開始します！")

    while True:
        play_round()

        while True:
            again = input("もう一度やりますか？ (y/n): ").strip().lower()
            if again in ("y", "n"):
                break
            print("「y」か「n」で答えてください。")

        if again == "n":
            print("ゲームを終了します。")
            break


if __name__ == "__main__":
    main()
