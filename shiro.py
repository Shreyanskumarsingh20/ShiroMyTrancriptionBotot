"""Shiro's animated night sky, drawn at double resolution for smooth edges."""
from math import sin, cos, pi
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageColor

SIZE = (632, 354)
NIGHT = "#15152b"
INK = "#321e56"


def point(x, y):
    return round(2*x), round(2*y)


def oval(draw, x, y, rx, ry, color):
    draw.ellipse((point(x-rx, y-ry), point(x+rx, y+ry)), fill=color)


def star(draw, x, y, r, color):
    draw.polygon([point(x + r*cos(i*pi/4)*(1 if i%2 == 0 else .37),
                        y + r*sin(i*pi/4)*(1.18 if i%2 == 0 else .37))
                  for i in range(8)], fill=color)


def curve(start, *segments):
    points = [point(*start)]
    x, y = start
    for a,b,c,d,e,f in segments:
        for n in range(1, 21):
            t = n/20
            u = 1-t
            points.append(point(u**3*x+3*u*u*t*a+3*u*t*t*c+t**3*e,
                                u**3*y+3*u*u*t*b+3*u*t*t*d+t**3*f))
        x,y = e,f
    return points


def gradient(size, base, lights):
    y, x = np.mgrid[:size[1], :size[0]] / 2
    rgb = np.full((*x.shape,3), ImageColor.getrgb(base), dtype=float)
    for cx,cy,w,h,color in lights:
        strength = np.exp(-((x-cx)/w)**2 - ((y-cy)/h)**2)
        rgb += (ImageColor.getrgb(color)-rgb)*strength[...,None]
    return Image.fromarray(rgb.astype("uint8"))


@lru_cache(maxsize=1)
def materials():
    sky = gradient(SIZE, NIGHT, [(154,82,101,58,"#6146a6"), (100,82,63,45,"#255577")])
    silk = gradient(SIZE,"#9073ed",[(109,58,38,44,"#7cf4ff"),(157,35,38,15,"#df9dff"),
                                    (191,24,22,19,"#ffe69e"),(100,102,25,31,"#ffc4ea")])
    skin = gradient((216,180),"#9371df",[(48,25,59,46,"#eee4ff"),(11,26,21,35,"#97edff"),
                    (79,28,39,41,"#ffddf2"),(57,38,39,33,"#fff6cc"),
                    (26,45,15,10,"#ffabc4"),(87,44,14,10,"#ffafc6"),(81,79,37,18,"#ffd0d2")])
    mask = Image.new("L",skin.size)
    oval(ImageDraw.Draw(mask),54,45,53,44,255)
    skin.putalpha(mask)
    return sky,silk,skin


def expression(state, status, elapsed, hour):
    if state == "hint":
        if status.startswith(("Typing complete","Copied","Preview ready","Sign-in")):
            return "joy"
        return "worried"
    if state == "error":
        return "worried"
    if state == "ready" and elapsed > 15 and (hour >= 22 or hour < 6) and elapsed % 22 < 4:
        return "sleepy"
    return state


def render(t, mood, level, gaze, mini):
    sky,silk,skin = materials()
    frame = sky.copy()
    draw = ImageDraw.Draw(frame)
    live = mood == "listen"
    sleepy = mood in ("load","sleepy")
    happy = mood == "joy"
    thinking = mood == "work"
    for i in range(42):
        x,y = (i*89+19)%306+5, (i*i*13+26*i)%113+25
        r = .6+.35*sin(t*2+i)
        if i%7 == 0:
            star(draw,x,y,2+r,"#b9c8ff")
        else:
            oval(draw,x,y,r,r,"#9697d8")

    bob = sin(t*2.6)*3
    if happy:
        bob -= abs(sin(t*6))*6
    if live:
        bob -= 3+level*4
    y = 103+bob
    sway = 7*sin(t*1.9)
    tip = 193+sway
    # A ribbon of starlight curls behind the head.
    plume = curve((134,y+19),
        (96,y+8,77,79+sway,87,65+sway),
        (86,84+sway,107,82,111,70),
        (113,21,169+sway,49,tip,23),
        (176+sway,14,158,16,146,23),
        (157,7,tip-10,10,tip+4,21),
        (tip+17,42,141,47,156,75),
        (161,92,147,y+13,134,y+19))
    mask = Image.new("L", SIZE)
    ImageDraw.Draw(mask).polygon(plume, fill=255)
    frame.paste(silk,(0,0),mask)
    draw.line(plume,fill="#efd3ff",width=2)
    draw.line(curve((114,70),(129,39,163,55,tip,25)),fill="#fff1e1",width=2)
    star(draw,tip+3,23,9+sin(4*t),"#ffcc78")
    star(draw,tip+3,23,6,"#fffde2")
    star(draw,133,48,4,"#ffffff")

    def orbit(a):
        return 158+76*cos(a), y+9+23*sin(a)-16*cos(a)

    def arc(start, color):
        draw.line([point(*orbit(start+pi*i/64)) for i in range(65)],fill=color,width=4)

    angle = t*(2.6 if thinking else 1.1)
    arc(pi,"#b7a5ec")
    if sin(angle)<0:
        oval(draw,*orbit(angle),4,4,"#ffe099")
    for side in (-1,1):
        oval(draw,158+side*22,y+39+side*3*sin(t*3),10,10,"#c4a7f9")
        lift = 17 if live else 26 if happy else 0
        hand_y = y+11-lift+side*4*sin(t*4)
        hand_x = 158+side*(56 if live or happy else 51)
        draw.line([point(158+side*39,y+15),point(hand_x,hand_y)],fill="#cbb0ff",width=35)
        oval(draw,hand_x,hand_y,9,10,"#efd5ff")
        oval(draw,hand_x+1,hand_y-4,4,3,"#fff0f2")
    frame.paste(skin,point(104,y-45),skin)
    draw.arc((point(105,y-44),point(211,y+44)),174,333,fill="#fff1fc",width=3)

    blink = min(1,abs((t+.15)%3.7-.15)*10)
    look = 5*sin(t*3) if thinking else gaze*4
    face_y = y-7+(3 if sleepy else -3 if thinking else 0)
    for side in (-1,1):
        x = 158+side*23+look
        if happy or sleepy or blink<.22:
            bend = -8 if happy else 7
            draw.line(curve((x-8,face_y),(x-4,face_y+bend,x+4,face_y+bend,x+8,face_y)),fill=INK,width=6)
        else:
            h = (13+level*3 if live else 11)*blink
            oval(draw,x,face_y,9,h,INK)
            oval(draw,x,face_y+h*.37,7,h*.54,"#7446c0")
            oval(draw,x,face_y+h*.65,5,h*.24,"#d899ff")
            oval(draw,x-3,face_y-h*.42,3.4,3.4*blink,"white")
            oval(draw,x+4,face_y,1.5,1.5*blink,"white")
        if mood=="worried":
            slope = 4
            draw.line([point(x-side*5,face_y-17-slope),point(x+side*5,face_y-17)],fill="#885495",width=4)
        for i in (0,4):
            oval(draw,158+side*(31+i),y+6,1,2,"#fff0de")
    mouth_x, mouth_y = 158+look,face_y+11
    if live or thinking or sleepy:
        oval(draw,mouth_x,mouth_y,3.5,3+level*5 if live else 2.5,INK)
    elif mood=="worried":
        draw.line(curve((mouth_x-6,mouth_y+3),(mouth_x-3,mouth_y-3,mouth_x+3,mouth_y-3,mouth_x+6,mouth_y+3)),fill=INK,width=4)
    else:
        depth = 10 if happy else 7
        draw.chord((point(mouth_x-8,mouth_y-depth),point(mouth_x+8,mouth_y+depth)),0,180,fill="#9a3662")
        oval(draw,mouth_x,mouth_y+depth*.58,4,depth*.32,"#ff99af")
    arc(0,"#ffe4ab")
    if sin(angle)>=0:
        oval(draw,*orbit(angle),4,4,"#ffcc69")
        oval(draw,*orbit(angle),2,2,"white")
    star(draw,171,y+21,7,"#fff7ce")
    for side in (-1,1):
        if live:
            for i in range(5):
                x = 158+side*(84+8*i)
                h = 2+level*(10+8*sin(t*12+i))
                draw.line([point(x,95-h),point(x,95+h)],fill="#8df5df",width=7)
        else:
            star(draw,158+side*88,66+side*11,5+2*sin(t*3+side),"#ffd88d")
    if mini:
        frame = frame.crop((140,0,492,352))
        corners = Image.new("L", frame.size)
        ImageDraw.Draw(corners).rounded_rectangle((0,0,351,351), radius=100, fill=255)
        frame.putalpha(corners)
        return frame.resize((94,94),Image.Resampling.LANCZOS)
    corners = Image.new("L", SIZE)
    ImageDraw.Draw(corners).rounded_rectangle((0,0,631,390), radius=42, fill=255)
    frame.putalpha(corners)
    return frame.resize((316,177),Image.Resampling.LANCZOS)
