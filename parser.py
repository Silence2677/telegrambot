# Курсы валют к базовой валюте (KGS) — используем обычный словарь (dict)
EXCHANGE_RATES = {
    "KGS": 1.0,
    "USD": 87.45,
    "EUR": 93.34,
    "RUB": 1.05
}

# Ключевые слова для определения дохода и расхода
INCOME_WORDS = ["received", "salary", "bonus", "freelance", "income", "got"]
EXPENSE_WORDS = ["paid", "spent", "bought", "bill", "coffee", "groceries", "outcome", "expense"]

# Предлоги и мусорные слова, которые можно убрать из описания
STOP_WORDS = ["for", "from", "to", "in", "on", "at"]


def detect_currency(word):
    """Определяет код валюты по слову или символу."""
    w = word.lower().strip(".,!?")
    if "$" in w or "usd" in w:
        return "USD"
    elif "€" in w or "eur" in w:
        return "EUR"
    elif "₽" in w or "rub" in w:
        return "RUB"
    elif "kgs" in w or "som" in w or "сом" in w or w == "с":
        return "KGS"
    return None


def clean_number(word):
    """Пытается вытащить число (float) из слова, даже если рядом есть знак или валюта."""
    # Убираем знаки валют и плюсы/минусы, чтобы проверить число
    cleaned = word.lower()
    for symbol in ["$", "€", "₽", "usd", "eur", "rub", "kgs", "som", "сом", "с.", "с", ",", "+"]:
        cleaned = cleaned.replace(symbol, "")

    # Если остался минус в начале — запоминаем и убираем для проверки
    is_negative = False
    if cleaned.startswith("-"):
        is_negative = True
        cleaned = cleaned[1:]

    # Проверяем, является ли оставшаяся строка числом (целым или с точкой)
    if cleaned.replace(".", "", 1).isdigit() and cleaned != "":
        return float(cleaned), is_negative
    return None, False


def parse_line(line):
    """Разбирает одну строку транзакции независимо от порядка слов."""
    words = line.strip().split()

    amount = None
    currency = None
    tx_type = None
    note_words = []

    for word in words:
        w_low = word.lower()

        # 1. Проверяем, есть ли в слове валюта (например, "USD" или "-4.50$")
        found_curr = detect_currency(word)
        if found_curr and currency is None:
            currency = found_curr

        # 2. Проверяем, есть ли в слове знак + или - перед числом
        if word.startswith("+") and tx_type is None:
            tx_type = "INCOME"
        elif word.startswith("-") and tx_type is None:
            tx_type = "EXPENSE"

        # 3. Проверяем, является ли слово числом
        num, is_neg = clean_number(word)
        if num is not None and amount is None:
            amount = num
            if is_neg and tx_type is None:
                tx_type = "EXPENSE"
            # Если слово было чисто числом или числом с валютой, в заметку его не добавляем
            continue

        # 4. Проверяем, является ли слово просто валютой (например, "KGS", "с.", "som")
        if found_curr and len(w_low.replace(".", "")) <= 3:
            continue

        # 5. Проверяем ключевые слова для определения INCOME / EXPENSE
        if w_low in INCOME_WORDS:
            if tx_type is None:
                tx_type = "INCOME"
            # Слова вроде "received" или "paid" — это глаголы действия, их не пишем в Note
            if w_low in ["received", "paid", "spent", "bought"]:
                continue

        if w_low in EXPENSE_WORDS:
            if tx_type is None:
                tx_type = "EXPENSE"
            if w_low in ["paid", "spent", "bought"]:
                continue

        # 6. Всё остальное (кроме лишних предлогов) идёт в описание (Note)
        if w_low not in STOP_WORDS:
            note_words.append(word)

    # Формируем описание
    note = " ".join(note_words)
    if note == "":
        note = "Uncategorized"

    # Возвращаем результат в виде словаря
    return {
        "amount": amount,
        "currency": currency,
        "type": tx_type,
        "note": note
    }


def convert_to_kgs(amount, currency):
    """Переводит сумму в базовую валюту KGS с помощью словаря EXCHANGE_RATES."""
    if amount is None or currency is None:
        return None
    rate = EXCHANGE_RATES.get(currency)
    if rate is None:
        return None
    return amount * rate


def main():
    input_file = "input.txt"
    output_file = "output_1.txt"

    total_income = 0.0
    total_outcome = 0.0
    skipped = 0
    report_lines = []

    report_lines.append("=== PARSED TRANSACTIONS ===")

    # Открываем входной файл для чтения
    with open(input_file, "r", encoding="utf-8") as f:
        lines = f.readlines()

    index = 1
    for line in lines:
        if line.strip() == "":
            continue

        tx = parse_line(line)
        amount = tx["amount"]
        currency = tx["currency"]
        tx_type = tx["type"]
        note = tx["note"]

        # Проверяем, чего не хватает
        warnings = []
        if amount is None:
            warnings.append("Missing amount")
        if currency is None:
            warnings.append("Missing currency")
        if tx_type is None:
            warnings.append("Missing type")

        if warnings:
            tx_type_display = "[UNKNOWN]"
            curr_display = currency if currency else "???"
            amt_display = f"{amount:7.2f}" if amount is not None else "   ?.??"
            warn_text = " & ".join(warnings)
            line_out = f"{index}. {tx_type_display:<9} | Amount: {amt_display} {curr_display} (    INVALID  ) | Note: {note} [Warning: {warn_text}]"
            skipped += 1
        else:
            kgs_amount = convert_to_kgs(amount, currency)
            if tx_type == "INCOME":
                total_income += kgs_amount
                tx_type_display = "[INCOME]"
            else:
                total_outcome += kgs_amount
                tx_type_display = "[EXPENSE]"

            line_out = f"{index}. {tx_type_display:<9} | Amount: {amount:7.2f} {currency} ({kgs_amount:11,.2f} KGS) | Note: {note}"

        report_lines.append(line_out)
        index += 1

    net_balance = total_income - total_outcome

    report_lines.append("")
    report_lines.append("=== FINANCIAL SUMMARY (Base: KGS) ===")
    report_lines.append(f"Total Income:  {total_income:12,.2f} KGS")
    report_lines.append(f"Total Outcome: {total_outcome:12,.2f} KGS")
    report_lines.append(f"Net Balance:   {net_balance:+12,.2f} KGS")
    report_lines.append(f"Skipped/Flagged Entries: {skipped}")

    # Записываем отчёт в выходной файл
    with open(output_file, "w", encoding="utf-8") as f:
        for r_line in report_lines:
            f.write(r_line + "\n")

    print(f"Готово! Отчёт сохранён в {output_file}")


if __name__ == "__main__":
    main()