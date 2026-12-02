/* Hitung elemen genap. */
class Tally {
    int tally(int[] numbers) {
        int count = 0;
        for (int item : numbers) {
            if (item % 2 == 0)
                count++;
        }
        return count;
    }
}
