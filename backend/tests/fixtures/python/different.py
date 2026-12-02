def rotate(items, step):
    cut = step % len(items)
    return items[cut:] + items[:cut]
