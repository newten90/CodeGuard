def read_numbers(line):
    pieces = line.strip().split(",")
    values = []
    for piece in pieces:
        text = piece.strip()
        if text:
            values.append(int(text))
    return values


def average(values):
    return sum(values) / len(values)
