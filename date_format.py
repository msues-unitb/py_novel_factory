# Helpers
def pad(val, max, min=0):
    if val is None:
        return None
    val = str(val)
    if len(val) == 0:
        return (max-1)*"0"+str(min)
    sgn = "" if val[0] != "-" else "-"
    val = val if val[0] not in ["-", "+"] else val[1:]
    return sgn + (max-len(val))*"0" + val

# Functions
def parse(string):
    year = string.split("-")[0]
    assert string[0] in ["-", "+"] or len(year) == 3 and int(year) >= 0, f"unexpected year format {string}"
    season = string[1:].split("-")[1]
    assert 1 <= int(season) <= 4, f"unexpected s format {string}"
    day = string[1:].split("-")[2].split(".")[0]
    assert len(day) == 2 and int(day) >= 1, f"unexpected d format {string}"
    time = string.split(".")[-1]
    assert len(string.split(".")) == 1 or 1 <= int(time) <= 5

    if string[0] == "-":
        index = 1
        y = "-"
    else:
        index = 0
        y = ""
            
    y += string.split('-')[index]
    s = string.split("-")[index+1]
    rest = string.split("-")[index+2].split(".")
    d = rest[0]
    t = None if len(rest) == 1 else int(rest[1])
    return int(y), int(s), int(d), t

def is_valid_date_string(string):
    try:
        parse(string)
        return True
    except Exception as e:
        print(e)
        return False

def string(y, s, d, t=None):
    y = pad(y, 3, 0)
    d = pad(d, 2, 1)
    return f"{y}-{s}-{d}.{t}" if t is not None else f"{y}-{s}-{d}"

def absolute(string):
    y,s,d,t = parse(string)
    return y*360*5 + (s-1)*90*5 + d*5 + (t if t is not None else 1) 

def add(_string, y=0, s=0, d=0, t=0):
    y0, s0, d0, t0 = parse(_string)

    t1 = None if t0 is None else t0 + t
    d1 = d0 + d
    s1 = s0 + s
    y1 = y0 + y

    if t1 is not None:
        if t1 < 1:
            borrow = (abs(t1) // 5) + (1 if abs(t1) % 5 != 0 else 0)
            d1 -= borrow
            t1 = 5 - (abs(t1) % 5) if t1 % 5 != 0 else 1
        elif t1 > 5:
            carry = (t1 - 1) // 5
            d1 += carry
            t1 = ((t1 - 1) % 5) + 1

    if d1 < 1:
        borrow = (abs(d1) // 90) + (1 if abs(d1) % 90 != 0 else 0)
        s1 -= borrow
        d1 = 90 - (abs(d1) % 90) if d1 % 90 != 0 else 1
    elif d1 > 90:
        carry = (d1 - 1) // 90
        s1 += carry
        d1 = ((d1 - 1) % 90) + 1

    if s1 < 1:
        borrow = (abs(s1) // 4) + (1 if abs(s1) % 4 != 0 else 0)
        y1 -= borrow
        s1 = 4 - (abs(s1) % 4) if s1 % 4 != 0 else 1
    elif s1 > 4:
        carry = (s1 - 1) // 4
        y1 += carry
        s1 = ((s1 - 1) % 4) + 1

    return string(y1, s1, d1, t1) 

def readable(string):
    y,s,d,t = parse(string)
    day_suffix = {
        1: "st",
        2: "nd",
        3: "rd"
    }
    season = {
        1: "Spring",
        2: "Summer",
        3: "Fall",
        4: "Winter"
    }
    day_suffix = day_suffix.get(d, "th")
    time = {
        1: "Morning",
        2: "Midday",
        3: "Afternoon",
        4: "Evening",
        5: "Night"
    }
    time_string = f"{time.get(t)} of the " if t else ""
    bef_aft = " before the Reoccurrence" if str(y)[0] == "-" else " after the Reoccurrence"
    return f"{time_string}{d}{day_suffix} day of {season[s]} {str(y).replace('-', '')}{bef_aft}"

# Handler
class DateObj():
    def __init__(self, string):
        self.string = string
        self.y, self.s, self.d, self.t = parse(string)
        self.absolute = absolute(string)
    
    def y(self, val):
        self.y = val
        self.udpate()
        
    def s(self, val):
        self.s = val
        self.udpate()

    def d(self, val):
        self.d = val
        self.udpate()

    def t(self, val):
        self.t = val
        self.udpate()

    def udpate(self):
        self.string = string(self.y, self.s, self.d, self.t)
        self.absolute = absolute(self.string)

    def __str__(self):
        return readable(self.string)
    
    #def __add__(self, other):
    #    if isinstance(other, str):
    #        return add(other, self.y, self.s, self.d, self.t)
    #    else:
    #        return NotImplemented
        
    def __eq__(self, other):
        if isinstance(other, DateObj):
            return (self.y, self.s, self.d, self.t) == (other.y, other.s, other.d, other.t)
        elif isinstance(other, str):
            return str == self.string
        else:
            return NotImplemented
        
    def __lt__(self, other):
        if isinstance(other, DateObj):
            return (self.y, self.s, self.d, self.t) < (other.y, other.s, other.d, other.t)
        elif isinstance(other, str):
            return self.__lt__(DateObj(other))
        return NotImplemented

    def __le__(self, other):
        if isinstance(other, DateObj):
            return self == other or self < other
        elif isinstance(other, str):
            return self.__le__(DateObj(other))
        return NotImplemented

    def __gt__(self, other):
        if isinstance(other, DateObj):
            return not self <= other
        elif isinstance(other, str):
            return self.__gt__(DateObj(other))
        return NotImplemented

    def __ge__(self, other):
        if isinstance(other, DateObj):
            return not self < other
        elif isinstance(other, str):
            return self.__ge__(DateObj(other))
        return NotImplemented
    
    def __sub__(self, other):
        return self.absolute - other.absolute
    
    def __add__(self, other):
        return self.absolute + other.absolute