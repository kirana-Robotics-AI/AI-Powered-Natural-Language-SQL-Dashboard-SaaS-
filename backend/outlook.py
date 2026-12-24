"""One-month baseline with strictly chronological evaluation."""
from statistics import mean, median


def serial(key):
    return int(key[:4])*12 + int(key[-2:])-1


def outlook(totals, counts, cutoff):
    history = []
    for key in sorted(totals, reverse=True):
        if key > cutoff:
            continue
        if counts[key] < 2 or (history and serial(history[-1])-serial(key)!=1):
            break
        history.append(key)
    if len(history)<9:
        return dict(reason="Select a cutoff with nine consecutive months of at least two orders each. Check missing or partial months.")
    history.reverse()
    values = [float(totals[key]) for key in history]
    errors, flags = [], []
    for i in range(3,len(values)):
        estimate = mean(values[i-3:i])
        error = values[i]-estimate
        if len(errors)>=6:
            window = errors[-12:]
            center = median(window)
            scale = median(abs(v-center) for v in window)
            if abs(error-center)>max(4.5*scale,0.005):
                flags.append(dict(month=history[i],actual=values[i],estimate=estimate))
        errors.append(error)
    year, month = divmod(serial(history[-1])+1,12)
    return dict(start=history[0],end=history[-1],target=f"{year:04}-{month+1:02}",
                estimate=mean(values[-3:]),mae=mean(map(abs,errors)),tests=len(errors),
                flags=flags,screened=max(0,len(errors)-6))
