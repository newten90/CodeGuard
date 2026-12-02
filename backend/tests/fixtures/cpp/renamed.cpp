// Hitung elemen genap.
int tally(const int *numbers, int length)
{
    int count = 0;
    for (int pos = 0; pos < length; ++pos) {
        if (numbers[pos] % 2 == 0) ++count;
    }
    return count;
}
