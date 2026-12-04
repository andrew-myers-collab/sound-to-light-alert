"""Radix-2 FFT in plain Python. Uses only math."""
import math

_plans = {}


def _plan(n):
    plan = _plans.get(n)
    if plan is None:
        bits = n.bit_length() - 1
        rev = []
        for i in range(n):
            r = 0
            for b in range(bits):
                if i & (1 << b):
                    r |= 1 << (bits - 1 - b)
            rev.append(r)
        cs = [math.cos(2 * math.pi * k / n) for k in range(n // 2)]
        sn = [-math.sin(2 * math.pi * k / n) for k in range(n // 2)]
        plan = (rev, cs, sn)
        _plans[n] = plan
    return plan


def fft(re, im):
    """Transform the lists re and im in place. The length must be a power of 2."""
    n = len(re)
    rev, cs, sn = _plan(n)
    for i in range(n):
        j = rev[i]
        if i < j:
            re[i], re[j] = re[j], re[i]
            im[i], im[j] = im[j], im[i]
    size = 2
    while size <= n:
        half = size // 2
        step = n // size
        for start in range(0, n, size):
            k = 0
            for j in range(start, start + half):
                a = j + half
                wr = cs[k]
                wi = sn[k]
                tr = re[a] * wr - im[a] * wi
                ti = re[a] * wi + im[a] * wr
                re[a] = re[j] - tr
                im[a] = im[j] - ti
                re[j] += tr
                im[j] += ti
                k += step
        size *= 2
