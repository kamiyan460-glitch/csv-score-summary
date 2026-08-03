def calculate(a, operator, b):
    if operator == "+":
        return a + b
    elif operator == "-":
        return a - b
    elif operator == "*":
        return a * b
    elif operator == "/":
        if b == 0:
            raise ZeroDivisionError("0で割ることはできません")
        return a / b
    else:
        raise ValueError(f"不正な演算子です: {operator}")


def show_history(history):
    if not history:
        print("履歴はまだありません。")
        return
    print("=== 計算履歴 ===")
    for i, entry in enumerate(history, 1):
        print(f"{i}: {entry}")


def main():
    print("=== 簡単な計算機 ===")
    history = []

    while True:
        print("\n1: 計算する  2: 履歴を表示  3: 終了")
        choice = input("選択してください (1/2/3): ").strip()

        if choice == "1":
            try:
                a = float(input("1つ目の数値を入力してください: "))
                operator = input("演算子を入力してください (+, -, *, /): ").strip()
                b = float(input("2つ目の数値を入力してください: "))

                result = calculate(a, operator, b)
                entry = f"{a} {operator} {b} = {result}"
                print(f"結果: {entry}")
                history.append(entry)

            except ValueError as e:
                print(f"エラー: {e}" if str(e) else "エラー: 数値または演算子の入力が正しくありません")
            except ZeroDivisionError as e:
                print(f"エラー: {e}")

        elif choice == "2":
            show_history(history)

        elif choice == "3":
            print("終了します。")
            break

        else:
            print("1, 2, 3 のいずれかを入力してください。")


if __name__ == "__main__":
    main()
