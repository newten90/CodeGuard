# Jumlahkan elemen genap.
def tally(numbers):
    count = 0

    for item in numbers:
        if item % 2 == 0:  # angka genap
            count += 1
    return count
