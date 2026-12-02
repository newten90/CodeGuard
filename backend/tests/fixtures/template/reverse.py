def read_numbers(line):
    pieces = line.strip().split(",")
    values = []
    for piece in pieces:
        text = piece.strip()
        if text:
            values.append(int(text))
    return values


def reverse(values):
    return values[::-1]
