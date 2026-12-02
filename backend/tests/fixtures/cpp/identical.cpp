int count_even(const int* values, int size) {
    int total = 0;
    for (int i = 0; i < size; ++i) {
        if (values[i] % 2 == 0) ++total;
    }
    return total;
}
