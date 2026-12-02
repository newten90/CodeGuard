class Clock {
    private long ticks;
    void reset() { ticks = 0L; }
    long advance() { return ++ticks; }
}
