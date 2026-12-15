def get_word_ngrams(text, n):
    # Разбиваем текст на слова (простой сплит по пробелам)
    words = text.lower().split()

    ngrams = []
    # Проходим циклом по словам до тех пор,
    # пока от текущей позиции можно собрать n слов
    for i in range(len(words) - n + 1):
        ngram = " ".join(words[i: i + n])
        ngrams.append(ngram)

    return ngrams


# Пример использования:
text = "машина едет по ночной дороге"

print("Униграммы (n=1):", get_word_ngrams(text, 1))
print("Биграммы (n=2):", get_word_ngrams(text, 2))
print("Триграммы (n=3):", get_word_ngrams(text, 3))