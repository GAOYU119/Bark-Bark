"""The eleven dogs of Bark Bark.

Every breed carries both its looks (colours, ears, tail, muzzle, markings) and
its temperament (how lively it is, whether it keeps its tongue out, how stern
its brow is, and what it says during the shift handover).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class Breed:
    id: str
    name: str
    latin: str
    temperament: str

    # ---- personality -----------------------------------------------------
    energy: float = 0.6        # 0..1: breathing, tail wag, blinking, ear flicks
    idle_mouth: float = 0.0    # resting open mouth amount (0 = shut, 0.42 = tongue out)
    frown: float = 0.0         # 0..1: how stern the brow is
    bark_main: str = "汪！"
    bark_peak: str = "汪汪！"

    # ---- colours -----------------------------------------------------------
    coat: str = "#D89A4E"
    coat_dark: str = "#B87B3A"
    cream: str = "#F8E2BC"
    ear_inner: str = "#EFA79B"
    nose: str = "#2B2523"
    eye: str = "#3A2A20"
    collar: str = "#3A7BD5"

    # ---- art switches --------------------------------------------------------
    eye_style: str = "dark"    # dark / husky / amber
    markings: str = "dahuang"  # dahuang / golden / labrador / shiba / husky / corgi / collie / poodle / bichon / samoyed / doberman
    ears: str = "erect"        # erect / semi / floppy / curly / pointed
    tail: str = "curl"         # curl / plume / otter / short / docked / pom
    head_shape: str = "cheeky"  # round / broad / cheeky / cloud / wedge / sleek / puff / poodle
    tongue: bool = True

    # ---- proportions ---------------------------------------------------------
    head_scale: float = 1.0
    eye_gap: float = 26.0
    muzzle_w: float = 36.0
    muzzle_h: float = 26.0
    muzzle_y: float = 16.0
    nose_w: float = 16.0
    mouth_y: float = 26.0
    smile_w: float = 18.0
    tongue_scale: float = 1.0
    ear_size: float = 1.0
    ear_spread: float = 1.0
    ear_len: float = 1.0
    body_w: float = 1.0
    collar_y: float = 234.0
    leg_len: float = 42.0

    # ---- fluff / extra details ------------------------------------------------
    fluffy: bool = False
    ruff: bool = False
    feathering: bool = False
    socks: bool = False


BREEDS: List[Breed] = [
    Breed(
        id="dahuang", name="中华田园犬", latin="Chinese Rural Dog", temperament="忠诚",
        energy=0.6, idle_mouth=0.18, frown=0.0,
        coat="#D89A4E", coat_dark="#B87B3A", cream="#F8E2BC", ear_inner="#EFA79B",
        nose="#2B2523", eye="#3A2A20", collar="#3A7BD5",
        markings="dahuang", ears="erect", tail="curl", head_shape="cheeky",
        head_scale=1.0, eye_gap=26, muzzle_w=36, muzzle_h=26, muzzle_y=16,
        nose_w=16, mouth_y=26, smile_w=18, ear_size=1.0, body_w=1.0,
        collar_y=234, leg_len=42,
    ),
    Breed(
        id="golden", name="金毛寻回犬", latin="Golden Retriever", temperament="暖男",
        energy=0.75, idle_mouth=0.32, frown=0.0,
        coat="#E2A64E", coat_dark="#C5863A", cream="#FBEBCB", ear_inner="#E9A896",
        nose="#2A2422", eye="#3A2A1E", collar="#E4573D",
        markings="golden", ears="floppy", tail="plume", head_shape="broad",
        head_scale=1.04, eye_gap=27, muzzle_w=38, muzzle_h=27, muzzle_y=18,
        nose_w=18, mouth_y=27, smile_w=20, ear_len=1.06, feathering=True,
        fluffy=True, body_w=1.0, collar_y=232, leg_len=44,
    ),
    Breed(
        id="labrador", name="拉布拉多", latin="Labrador Retriever", temperament="憨厚",
        energy=0.55, idle_mouth=0.30, frown=0.0,
        coat="#E9C46A", coat_dark="#CFA650", cream="#FBF0D4", ear_inner="#E9B5A2",
        nose="#4A3A31", eye="#3A2C22", collar="#2E8B78",
        markings="labrador", ears="floppy", tail="otter", head_shape="broad",
        head_scale=1.03, eye_gap=27, muzzle_w=40, muzzle_h=27, muzzle_y=18,
        nose_w=16.5, mouth_y=26, smile_w=21, ear_len=0.80, tongue_scale=0.95,
        body_w=1.05, collar_y=236, leg_len=44,
    ),
    Breed(
        id="shiba", name="柴犬", latin="Shiba Inu", temperament="傲娇",
        energy=0.45, idle_mouth=0.0, frown=0.14,
        bark_main="哼汪！", bark_peak="汪汪！",
        coat="#D98A48", coat_dark="#B96D36", cream="#F7E7CC", ear_inner="#EFA79B",
        nose="#2B2523", eye="#3A2A20", collar="#D94F70",
        markings="shiba", ears="erect", tail="curl", head_shape="cheeky",
        head_scale=0.99, eye_gap=25, muzzle_w=32, muzzle_h=24, muzzle_y=15,
        nose_w=15, mouth_y=25, smile_w=15, ear_size=0.86, ear_spread=1.04,
        tongue_scale=0.9, body_w=1.0, collar_y=228, leg_len=38,
    ),
    Breed(
        id="husky", name="哈士奇", latin="Siberian Husky", temperament="戏精",
        energy=0.95, idle_mouth=0.30, frown=0.12,
        bark_main="嗷呜～", bark_peak="嗷呜呜～",
        coat="#6E7F93", coat_dark="#506074", cream="#FFFFFF", ear_inner="#E7B2B2",
        nose="#22252B", eye="#4FB3E8", collar="#E23B3B",
        eye_style="husky", markings="husky", ears="erect", tail="curl",
        head_shape="cheeky", head_scale=1.01, eye_gap=27, muzzle_w=34,
        muzzle_h=26, muzzle_y=16, nose_w=15, mouth_y=26, smile_w=18,
        ear_size=1.12, tongue_scale=1.05, body_w=1.02, collar_y=228, leg_len=46,
    ),
    Breed(
        id="corgi", name="柯基犬", latin="Welsh Corgi", temperament="元气",
        energy=0.9, idle_mouth=0.34, frown=0.0,
        bark_main="汪汪！", bark_peak="汪汪汪！",
        coat="#DE9A4E", coat_dark="#BF7A38", cream="#FBF0DA", ear_inner="#F2A9A0",
        nose="#2B2523", eye="#3A2A20", collar="#F2A93B",
        markings="corgi", ears="erect", tail="short", head_shape="cheeky",
        head_scale=0.99, eye_gap=27, muzzle_w=36, muzzle_h=26, muzzle_y=16,
        nose_w=16, mouth_y=26, smile_w=20, ear_size=1.28, ear_spread=1.14,
        socks=True, body_w=1.04, collar_y=236, leg_len=27,
    ),
    Breed(
        id="samoyed", name="萨摩耶", latin="Samoyed", temperament="微笑天使",
        energy=0.8, idle_mouth=0.42, frown=0.0,
        bark_main="汪汪～", bark_peak="汪汪汪～",
        coat="#F6F5F1", coat_dark="#DCDCD6", cream="#FFFFFF", ear_inner="#F3C6C0",
        nose="#2A2624", eye="#3B2E27", collar="#5B6CE0",
        markings="samoyed", ears="erect", tail="plume", head_shape="cloud",
        head_scale=1.04, eye_gap=26, muzzle_w=34, muzzle_h=26, muzzle_y=17,
        nose_w=15, mouth_y=28, smile_w=22, ear_size=1.06, ear_spread=1.05,
        tongue_scale=1.05, fluffy=True, ruff=True, socks=True, body_w=1.03,
        collar_y=250, leg_len=40,
    ),
    Breed(
        id="collie", name="边境牧羊犬", latin="Border Collie", temperament="学霸",
        energy=0.55, idle_mouth=0.10, frown=0.08,
        coat="#2F2F38", coat_dark="#1E1E26", cream="#F7F7F2", ear_inner="#E0A9A0",
        nose="#1D1D22", eye="#8A5A2B", collar="#2D8F5A",
        eye_style="amber", markings="collie", ears="semi", tail="plume",
        head_shape="wedge", head_scale=0.99, eye_gap=27, muzzle_w=30,
        muzzle_h=30, muzzle_y=30, nose_w=15, mouth_y=38, smile_w=16,
        ear_size=0.95, tongue_scale=0.9, ruff=True, socks=True, body_w=1.0,
        collar_y=244, leg_len=44,
    ),
    Breed(
        id="poodle", name="贵宾犬（泰迪）", latin="Toy Poodle", temperament="粘人",
        energy=0.6, idle_mouth=0.14, frown=0.0,
        bark_main="汪汪～", bark_peak="汪汪汪～",
        coat="#B56A3C", coat_dark="#8F4E2A", cream="#F2D3AE", ear_inner="#D6A086",
        nose="#2B211D", eye="#2E2118", collar="#D97FA5",
        markings="poodle", ears="curly", tail="pom", head_shape="poodle",
        head_scale=0.98, eye_gap=26, muzzle_w=30, muzzle_h=24, muzzle_y=18,
        nose_w=14.5, mouth_y=26, smile_w=15, ear_size=0.95, tongue_scale=0.85,
        fluffy=True, body_w=1.0, collar_y=250, leg_len=40,
    ),
    Breed(
        id="bichon", name="比熊犬", latin="Bichon Frise", temperament="软萌",
        energy=0.75, idle_mouth=0.22, frown=0.0,
        bark_main="呜汪～", bark_peak="汪汪～",
        coat="#FAF9F5", coat_dark="#E2E0D8", cream="#FFFFFF", ear_inner="#F3D3CE",
        nose="#2B2523", eye="#32261F", collar="#7A6FE0",
        markings="bichon", ears="curly", tail="pom", head_shape="puff",
        head_scale=0.97, eye_gap=26, muzzle_w=30, muzzle_h=24, muzzle_y=18,
        nose_w=15, mouth_y=26, smile_w=18, ear_size=0.9, tongue_scale=0.85,
        fluffy=True, socks=True, body_w=1.03, collar_y=250, leg_len=34,
    ),
    Breed(
        id="doberman", name="杜宾犬", latin="Doberman Pinscher", temperament="霸道",
        energy=0.45, idle_mouth=0.0, frown=0.92,
        bark_main="汪！！", bark_peak="汪汪！！",
        coat="#35343D", coat_dark="#1F1E26", cream="#C67B49", ear_inner="#7E4C3B",
        nose="#17161B", eye="#8A5A2E", collar="#C1121F",
        eye_style="amber", markings="doberman", ears="pointed", tail="docked",
        head_shape="sleek", head_scale=1.03, eye_gap=29.5, muzzle_w=31,
        muzzle_h=29, muzzle_y=32, nose_w=14, mouth_y=39, smile_w=17,
        ear_size=1.12, ear_spread=0.94, tongue_scale=0.95, socks=True,
        body_w=0.93, collar_y=246, leg_len=50,
    ),
]

BREED_MAP: Dict[str, Breed] = {b.id: b for b in BREEDS}
DEFAULT_BREED_ID = "dahuang"


def get_breed(breed_id: str) -> Breed:
    """Return the breed for *breed_id* (falling back to the default dog)."""
    return BREED_MAP.get(breed_id, BREED_MAP[DEFAULT_BREED_ID])