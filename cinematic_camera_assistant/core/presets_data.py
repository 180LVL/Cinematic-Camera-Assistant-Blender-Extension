"""Static production data: shot profiles, lenses, camera formats, lighting,
commercial styles, colour grades, output formats and the built-in library.

Angles are in degrees. Azimuth 0 = in front of the subject, positive values
move the camera towards the viewer's right. Elevation is measured from the aim
point. ``margin`` is the empty band around the subject in normalised frame
units (0 = edge to edge, 0.5 = subject fills half the frame). ``place`` moves
the subject centre inside the frame (NDC, -1..1) via lens shift. ``region``
restricts framing to part of the subject: (bottom, top, width, side-centre)
as fractions of the subject-aligned box.
"""

# ---------------------------------------------------------------------------
# Shot profiles
# ---------------------------------------------------------------------------

def _shot(name, cat, desc, az, el, lens, margin=(0.12, 0.12), place=(0.0, 0.0), roll=0.0,
          region=None, aim=(0.0, 0.0, 0.0), fstop=4.0, light='THREE_POINT', move='PUSH_IN'):
    return {
        "name": name, "category": cat, "desc": desc, "azimuth": az, "elevation": el,
        "lens": lens, "margin": margin, "place": place, "roll": roll, "region": region,
        "aim": aim, "fstop": fstop, "light": light, "move": move,
    }


SHOTS = {
    # --- Product cinematography -------------------------------------------
    'PRODUCT_HERO': _shot("Premium Product Hero", 'PRODUCT',
                          "Slightly low three-quarter hero framing with breathing room",
                          30, 10, 85, (0.16, 0.16), (0.0, -0.04), fstop=5.6,
                          light='PRO_PRODUCT', move='ARC'),
    'LUXURY': _shot("Luxury Commercial", 'PRODUCT',
                    "Long lens, low elevation, generous negative space above",
                    22, 5, 85, (0.24, 0.24), (0.0, -0.12), fstop=4.0,
                    light='LUXURY_PRODUCT', move='SLOW_ROTATION'),
    'THREE_QUARTER': _shot("Three-Quarter Product View", 'PRODUCT',
                           "Classic 40° catalogue three-quarter showing front and side",
                           40, 18, 85, (0.13, 0.13), fstop=8.0, light='PRO_PRODUCT', move='ARC'),
    'FRONT': _shot("Front Product Shot", 'PRODUCT', "Straight-on product front, flattering long lens",
                   0, 6, 100, (0.15, 0.15), fstop=8.0, light='PRO_PRODUCT', move='PUSH_IN'),
    'SIDE': _shot("Side Product Shot", 'PRODUCT', "Pure profile view of the product",
                  90, 6, 100, (0.15, 0.15), fstop=8.0, light='PRO_PRODUCT', move='TRUCK_RIGHT'),
    'REAR': _shot("Rear Product Shot", 'PRODUCT', "Rear three-quarter detail of the product",
                  150, 14, 85, (0.15, 0.15), fstop=8.0, light='PRO_PRODUCT', move='ARC'),
    'TOP': _shot("Top Product Shot", 'PRODUCT', "Near top-down flat-lay composition",
                 0, 86, 60, (0.14, 0.14), fstop=8.0, light='HIGH_KEY', move='SLOW_ROTATION'),
    'MACRO': _shot("Macro Detail Shot", 'PRODUCT', "Tight detail on the upper front corner",
                   25, 15, 105, (0.04, 0.04), region=(0.6, 1.0, 0.4, 0.35), aim=(0.35, 0.0, 0.6),
                   fstop=4.0, light='PRODUCT_SHOWCASE', move='FOCUS_PULL'),
    'BEAUTY': _shot("Product Beauty Shot", 'PRODUCT', "Soft long-lens beauty angle with shallow focus",
                    35, 8, 100, (0.18, 0.18), (-0.18, 0.0), fstop=2.8, light='HOLLYWOOD', move='PUSH_IN'),
    'FLOATING': _shot("Floating Product Shot", 'PRODUCT', "Slightly-below angle that makes the product hover",
                      30, -6, 85, (0.2, 0.2), (0.0, 0.06), fstop=4.0, light='DRAMATIC_RIM', move='PEDESTAL_UP'),
    'MINIMAL': _shot("Minimal Studio Shot", 'PRODUCT', "Small subject in a calm, mostly empty frame",
                     0, 10, 100, (0.34, 0.34), (0.0, -0.1), fstop=5.6, light='HIGH_KEY', move='PUSH_IN'),
    'CATALOG': _shot("Catalog Photography", 'PRODUCT', "Tight, evenly lit, everything in focus",
                     30, 25, 85, (0.08, 0.08), fstop=11.0, light='HIGH_KEY', move='TURNTABLE'),
    'ROTATING': _shot("Rotating Product Presentation", 'PRODUCT', "Turntable-ready framing with safe margins",
                      0, 15, 85, (0.18, 0.18), fstop=8.0, light='PRO_PRODUCT', move='TURNTABLE'),

    # --- Film cinematography ----------------------------------------------
    'EXTREME_WIDE': _shot("Extreme Wide Shot", 'FILM', "Subject tiny in a vast environment",
                          15, 12, 18, (0.78, 0.78), (0.0, -0.3), fstop=11.0, light='MOONLIGHT', move='AERIAL'),
    'ESTABLISHING': _shot("Establishing Shot", 'FILM', "High, wide location reveal",
                          25, 25, 24, (0.62, 0.62), (0.0, -0.2), fstop=8.0, light='THREE_POINT', move='CRANE_DOWN'),
    'WIDE': _shot("Wide Shot", 'FILM', "Full subject head to toe", 10, 5, 28, (0.2, 0.2),
                  fstop=5.6, move='TRACKING'),
    'MEDIUM_WIDE': _shot("Medium Wide Shot", 'FILM', "Knees-up cowboy framing", 10, 3, 35,
                         (0.08, 0.06), region=(0.3, 1.0, 1.0, 0.0), fstop=4.0, move='DOLLY_IN'),
    'MEDIUM': _shot("Medium Shot", 'FILM', "Waist-up narrative framing", 10, 2, 50,
                    (0.1, 0.05), region=(0.48, 1.0, 1.0, 0.0), fstop=2.8, move='DOLLY_IN'),
    'MEDIUM_CLOSE': _shot("Medium Close-Up", 'FILM', "Chest-up framing", 10, 2, 65,
                          (0.1, 0.04), region=(0.62, 1.0, 0.8, 0.0), fstop=2.8, move='PUSH_IN'),
    'CLOSE_UP': _shot("Close-Up", 'FILM', "Head and shoulders", 8, 1, 85, (0.05, 0.03),
                      region=(0.76, 1.0, 0.55, 0.0), fstop=2.0, light='HOLLYWOOD', move='PUSH_IN'),
    'EXTREME_CLOSE': _shot("Extreme Close-Up", 'FILM', "Eyes / small detail fills the frame", 5, 0, 100,
                           (0.0, 0.0), region=(0.86, 0.96, 0.35, 0.0), fstop=2.8, light='HOLLYWOOD',
                           move='FOCUS_PULL'),
    'LOW_ANGLE': _shot("Low Angle Hero Shot", 'FILM', "Looking up to convey power", 10, -18, 28,
                       (0.12, 0.12), (0.0, 0.05), fstop=4.0, light='DRAMATIC_RIM', move='CRANE_UP'),
    'HIGH_ANGLE': _shot("High Angle Shot", 'FILM', "Looking down to diminish the subject", 20, 40, 35,
                        (0.14, 0.14), fstop=5.6, move='CRANE_DOWN'),
    'DUTCH': _shot("Dutch Angle", 'FILM', "Canted horizon for tension", 15, 5, 35, (0.14, 0.14),
                   roll=15.0, fstop=4.0, light='FILM_NOIR', move='HANDHELD'),
    'OVER_SHOULDER': _shot("Over-the-Shoulder", 'FILM',
                           "Subject on the right third as seen past a partner's shoulder",
                           22, 6, 75, (0.08, 0.06), (0.3, 0.0), region=(0.6, 1.0, 0.8, 0.0),
                           fstop=2.8, move='DOLLY_IN'),
    'POV': _shot("Point of View", 'FILM', "Eye-level wide view as if through a character's eyes",
                 0, 0, 24, (0.18, 0.18), aim=(0.0, 0.0, 0.4), fstop=5.6, move='STEADICAM'),
    'TRACKING_COMP': _shot("Tracking Composition", 'FILM', "Profile framing with leading room ahead",
                           80, 3, 50, (0.14, 0.14), (-0.28, 0.0), fstop=4.0, move='TRACKING'),
    'SYMMETRICAL': _shot("Symmetrical Composition", 'FILM', "Dead-centre, level, perfectly square-on",
                         0, 0, 35, (0.2, 0.2), fstop=5.6, move='PUSH_IN'),
    'LEADING_LINES': _shot("Leading Lines Composition", 'FILM',
                           "Low wide view so floor lines converge on the subject",
                           0, 3, 18, (0.36, 0.36), (0.0, 0.08), aim=(0.0, 0.0, -0.3), fstop=8.0,
                           move='DOLLY_IN'),
    'DYNAMIC_PERSPECTIVE': _shot("Dynamic Perspective", 'FILM', "Close, wide and low for exaggerated depth",
                                 35, -12, 18, (0.1, 0.1), roll=4.0, fstop=4.0, move='ARC'),

    # --- Cinematic hero angles ---------------------------------------------
    'HERO_LOW_FRONT': _shot("Low Front Hero", 'HERO', "Powerful low-angle frontal hero", 0, -15, 28,
                            (0.1, 0.1), (0.0, 0.05), fstop=4.0, light='DRAMATIC_RIM', move='PUSH_IN'),
    'HERO_HIGH_3Q': _shot("High Three-Quarter Hero", 'HERO', "Elevated three-quarter that reads the form",
                          40, 30, 50, (0.14, 0.14), fstop=5.6, light='PRODUCT_SHOWCASE', move='ORBIT_90'),
    'HERO_SIDE': _shot("Side Hero", 'HERO', "Long-lens profile with leading room", 85, 0, 85,
                       (0.14, 0.14), (-0.15, 0.0), fstop=4.0, light='DRAMATIC_RIM', move='TRUCK_LEFT'),
    'HERO_DRAMATIC_CU': _shot("Dramatic Close-Up", 'HERO', "Low tight close-up with telephoto compression",
                              20, -5, 100, (0.02, 0.02), region=(0.7, 1.0, 0.6, 0.0), fstop=2.0,
                              light='LOW_KEY', move='PUSH_IN'),
    'HERO_WIDE_ENV': _shot("Wide Environmental Hero", 'HERO', "Hero small and low in a big world",
                           20, -5, 20, (0.55, 0.55), (0.0, -0.15), fstop=8.0, light='MOONLIGHT',
                           move='PULL_BACK'),
    'HERO_SYMMETRICAL': _shot("Centered Symmetrical Hero", 'HERO', "Perfect centre framing from just below",
                              0, -6, 35, (0.15, 0.15), fstop=5.6, light='HOLLYWOOD', move='PUSH_IN'),
}

SHOT_CATEGORIES = [
    ('PRODUCT', "Product Cinematography", "Product and commercial photography framings", 'PACKAGE', 0),
    ('FILM', "Film Cinematography", "Narrative shot sizes and angles", 'SEQUENCE', 1),
    ('HERO', "Cinematic Hero Angles", "Dramatic hero framings", 'OUTLINER_OB_LIGHT', 2),
]


def shot_items(category=None):
    items = []
    for i, (key, s) in enumerate(SHOTS.items()):
        if category is None or s["category"] == category:
            items.append((key, s["name"], s["desc"], i))
    return items


# ---------------------------------------------------------------------------
# Multi-camera coverage
# ---------------------------------------------------------------------------

def _cov(preset, az=None, el=None, label=None):
    return {"preset": preset, "azimuth": az, "elevation": el, "label": label}


COVERAGE = {
    '4': [_cov('FRONT'), _cov('THREE_QUARTER'), _cov('SIDE'), _cov('PRODUCT_HERO', label="Hero")],
    '8': [_cov('FRONT'), _cov('THREE_QUARTER'), _cov('THREE_QUARTER', az=-40, label="3Q Left"),
          _cov('SIDE'), _cov('REAR'), _cov('TOP'), _cov('PRODUCT_HERO', label="Hero"), _cov('MACRO')],
    '12': None,  # filled below
    '16': None,
}
COVERAGE['12'] = COVERAGE['8'] + [
    _cov('SIDE', az=-90, label="Side Left"), _cov('REAR', az=140, el=18, label="Rear 3Q"),
    _cov('HERO_LOW_FRONT'), _cov('LUXURY')]
# what a product camera operator shoots on set: hero, the four sides, catalogue, top, low, detail
COVERAGE['PRO'] = [
    _cov('PRODUCT_HERO', label="Hero"), _cov('FRONT'), _cov('THREE_QUARTER', label="3Q Right"),
    _cov('THREE_QUARTER', az=-40, label="3Q Left"), _cov('SIDE', label="Profile"),
    _cov('CATALOG', label="Catalog High"), _cov('TOP', label="Top Down"),
    _cov('FLOATING', label="Low Angle"), _cov('MACRO', label="Detail"), _cov('REAR', label="Rear 3Q")]
COVERAGE['16'] = COVERAGE['12'] + [
    _cov('HERO_HIGH_3Q'), _cov('BEAUTY'), _cov('MINIMAL'), _cov('HERO_WIDE_ENV')]


# ---------------------------------------------------------------------------
# Camera formats (sensor presets) and lenses
# ---------------------------------------------------------------------------

CAMERA_BODIES = {
    'BLENDER': ("Blender Default (36 mm)", 36.0, 24.0, 'AUTO',
                "Blender's default full-frame-width sensor"),
    'FULL_FRAME': ("Full Frame 35 mm Photo", 36.0, 24.0, 'HORIZONTAL',
                   "Standard 36 x 24 mm still photography format"),
    'SUPER35': ("Super 35 (generic)", 24.89, 18.66, 'HORIZONTAL',
                "Traditional Super 35 motion picture gate"),
    'ARRI_ALEXA_MINI': ("ARRI Alexa Mini - S35 Open Gate", 28.25, 18.17, 'HORIZONTAL',
                        "Sensor-size preset inspired by the Alexa Mini open gate format"),
    'ARRI_ALEXA_LF': ("ARRI Alexa LF - Open Gate", 36.70, 25.54, 'HORIZONTAL',
                      "Sensor-size preset inspired by the Alexa LF large format"),
    'RED_VRAPTOR': ("RED V-Raptor 8K VV", 40.96, 21.60, 'HORIZONTAL',
                    "Sensor-size preset inspired by the V-Raptor VistaVision format"),
    'SONY_VENICE': ("Sony Venice 2 - 8.6K 3:2", 36.0, 24.0, 'HORIZONTAL',
                    "Sensor-size preset inspired by the Venice 2 full-frame format"),
    'BLACKMAGIC_URSA': ("Blackmagic URSA 12K - S35", 27.03, 14.25, 'HORIZONTAL',
                        "Sensor-size preset inspired by the URSA Mini Pro 12K format"),
}

LENSES = {
    'L14': (14.0, "14 mm Ultra Wide", 4.0),
    'L18': (18.0, "18 mm Wide", 4.0),
    'L24': (24.0, "24 mm Wide", 4.0),
    'L28': (28.0, "28 mm", 4.0),
    'L35': (35.0, "35 mm", 2.8),
    'L50': (50.0, "50 mm Standard", 2.8),
    'L65': (65.0, "65 mm", 2.8),
    'L85': (85.0, "85 mm Portrait", 2.0),
    'L105': (105.0, "105 mm Macro", 4.0),
    'L135': (135.0, "135 mm Telephoto", 2.8),
}

LENS_KITS = {
    'PRODUCT_STD': ("Product Standard (85 mm f/8)", 85.0, 8.0, 9, 1.0),
    'PRODUCT_MACRO': ("Product Macro (105 mm f/5.6)", 105.0, 5.6, 9, 1.0),
    'PORTRAIT': ("Portrait (85 mm f/1.8)", 85.0, 1.8, 11, 1.0),
    'AUTO_WIDE': ("Automotive Wide (35 mm f/5.6)", 35.0, 5.6, 9, 1.0),
    'AUTO_DETAIL': ("Automotive Detail (135 mm f/4)", 135.0, 4.0, 9, 1.0),
    'CINE_35': ("Cinematic 35 mm (f/2)", 35.0, 2.0, 11, 1.0),
    'CINE_ANAMORPHIC': ("Anamorphic 50 mm (f/2.8, oval bokeh)", 50.0, 2.8, 11, 2.0),
    'ARCH_WIDE': ("Architecture 18 mm (f/8)", 18.0, 8.0, 7, 1.0),
}


# ---------------------------------------------------------------------------
# Lighting
# ---------------------------------------------------------------------------

def _light(role, kind, az, el, dist=3.0, size=1.0, color=(1.0, 1.0, 1.0), power=1.0,
           spot=45.0, blend=0.3, aim='SUBJECT', size_y=None):
    return {"role": role, "type": kind, "az": az, "el": el, "dist": dist, "size": size,
            "size_y": size_y, "color": color, "power": power, "spot": spot, "blend": blend,
            "aim": aim}


WARM = (1.0, 0.93, 0.85)
COOL = (0.86, 0.92, 1.0)
WHITE = (1.0, 1.0, 1.0)

LIGHTING = {
    'PRO_PRODUCT': ("Professional Product Commercial",
                    "Big 45° key softbox, fill two stops under, top light, twin strip rims and a background "
                    "light - the classic commercial product setup", [
        _light('KEY', 'AREA', -40, 35, 3.0, 2.0, WHITE, 1.0),
        _light('FILL', 'AREA', 55, 10, 3.5, 2.5, WHITE, 0.25),
        _light('ACCENT', 'AREA', 0, 80, 3.0, 2.0, WHITE, 0.35),
        _light('RIM', 'AREA', 140, 20, 2.8, 0.25, WHITE, 1.6, size_y=2.5),
        _light('RIM', 'AREA', -140, 20, 2.8, 0.25, WHITE, 1.2, size_y=2.5),
        _light('BACKGROUND', 'AREA', 0, 5, 2.0, 3.0, WHITE, 0.7, aim='BACKGROUND'),
    ]),
    'THREE_POINT': ("Three-Point Studio", "Key, fill and rim - the classic baseline", [
        _light('KEY', 'AREA', -45, 35, 3.0, 1.0, WARM, 1.0),
        _light('FILL', 'AREA', 50, 15, 3.5, 1.5, COOL, 0.3),
        _light('RIM', 'AREA', 160, 40, 3.0, 0.6, WHITE, 1.4),
    ]),
    'HOLLYWOOD': ("Hollywood Beauty", "Butterfly key, clamshell fill, twin kickers", [
        _light('KEY', 'AREA', 0, 40, 2.5, 1.2, WARM, 1.0),
        _light('FILL', 'AREA', 0, -15, 2.5, 1.5, WARM, 0.3),
        _light('RIM', 'AREA', 135, 30, 3.0, 0.5, WHITE, 0.9),
        _light('ACCENT', 'AREA', -135, 30, 3.0, 0.5, WHITE, 0.9),
        _light('BACKGROUND', 'AREA', 0, 10, 2.0, 2.0, WARM, 0.4, aim='BACKGROUND'),
    ]),
    'LUXURY_PRODUCT': ("Luxury Product Studio", "Overhead softbox, strip lights and warm background glow", [
        _light('KEY', 'AREA', 0, 75, 2.5, 2.5, WHITE, 1.0),
        _light('ACCENT', 'AREA', -100, 15, 2.5, 0.25, WHITE, 0.8, size_y=2.5),
        _light('ACCENT', 'AREA', 100, 15, 2.5, 0.25, WHITE, 0.8, size_y=2.5),
        _light('BACKGROUND', 'AREA', 0, 5, 2.0, 3.0, (1.0, 0.82, 0.6), 0.5, aim='BACKGROUND'),
    ]),
    'SOFTBOX_COMMERCIAL': ("Softbox Commercial", "Large soft key and fill with a top light", [
        _light('KEY', 'AREA', -40, 30, 3.0, 2.0, WHITE, 1.0),
        _light('FILL', 'AREA', 45, 20, 3.5, 2.5, WHITE, 0.5),
        _light('ACCENT', 'AREA', 0, 80, 3.0, 2.0, WHITE, 0.4),
    ]),
    'AUTOMOTIVE': ("Automotive Studio", "Huge overhead scrim and long side strips for clean reflections", [
        _light('KEY', 'AREA', 0, 88, 3.0, 4.0, WHITE, 1.0, size_y=2.0),
        _light('ACCENT', 'AREA', -90, 10, 3.0, 0.2, WHITE, 0.6, size_y=3.0),
        _light('ACCENT', 'AREA', 90, 10, 3.0, 0.2, WHITE, 0.6, size_y=3.0),
        _light('RIM', 'AREA', 180, 20, 3.0, 1.5, COOL, 0.5),
    ]),
    'FILM_NOIR': ("Film Noir", "Single hard raking key, deep shadows", [
        _light('KEY', 'SPOT', -70, 25, 3.0, 0.03, (1.0, 0.95, 0.9), 2.0, spot=30.0, blend=0.08),
        _light('FILL', 'AREA', 60, 0, 4.0, 1.0, COOL, 0.04),
        _light('BACKGROUND', 'SPOT', -30, 20, 2.5, 0.03, WHITE, 0.35, spot=40.0, blend=0.2, aim='BACKGROUND'),
    ]),
    'CYBERPUNK': ("Cyberpunk", "Saturated cyan/magenta split with orange accent", [
        _light('KEY', 'AREA', -70, 15, 2.5, 1.0, (0.0, 0.8, 1.0), 1.2),
        _light('RIM', 'AREA', 110, 20, 2.5, 1.0, (1.0, 0.0, 0.6), 1.5),
        _light('ACCENT', 'SPOT', 180, 50, 3.0, 0.1, (1.0, 0.35, 0.0), 0.8, spot=35.0),
    ]),
    'HORROR': ("Horror", "Uncanny under-light with a cold rim", [
        _light('KEY', 'AREA', 0, -45, 2.0, 0.2, (0.9, 1.0, 0.8), 1.0),
        _light('RIM', 'AREA', 170, 10, 3.0, 0.4, (0.6, 0.7, 1.0), 0.4),
    ]),
    'MOONLIGHT': ("Moonlight", "Cool high backlight with soft blue fill", [
        _light('KEY', 'AREA', 140, 55, 4.0, 2.0, (0.6, 0.7, 1.0), 1.2),
        _light('FILL', 'AREA', -40, 10, 4.0, 3.0, (0.4, 0.5, 0.8), 0.2),
    ]),
    'DRAMATIC_RIM': ("Dramatic Rim Lighting", "Twin rims carve the silhouette", [
        _light('RIM', 'AREA', 140, 25, 3.0, 0.5, WHITE, 1.5),
        _light('RIM', 'AREA', -140, 25, 3.0, 0.5, WHITE, 1.5),
        _light('FILL', 'AREA', 0, 10, 4.0, 2.0, COOL, 0.05),
    ]),
    'HIGH_KEY': ("High-Key Studio", "Bright, low-contrast, white background", [
        _light('KEY', 'AREA', -30, 30, 3.0, 2.5, WHITE, 1.0),
        _light('FILL', 'AREA', 30, 20, 3.0, 2.5, WHITE, 0.5),
        _light('ACCENT', 'AREA', 0, 80, 3.0, 2.0, WHITE, 0.3),
        _light('BACKGROUND', 'AREA', 0, 0, 2.0, 4.0, WHITE, 1.4, aim='BACKGROUND'),
    ]),
    'LOW_KEY': ("Low-Key Studio", "One small key and a rim, no fill", [
        _light('KEY', 'AREA', -80, 30, 2.5, 0.6, WARM, 1.0),
        _light('RIM', 'AREA', 150, 30, 3.0, 0.4, WHITE, 0.5),
    ]),
    'PRODUCT_SHOWCASE': ("Product Showcase", "Balanced key/fill/rim with background separation", [
        _light('KEY', 'AREA', -35, 40, 3.0, 1.5, WHITE, 1.0),
        _light('FILL', 'AREA', 60, 10, 3.5, 2.0, COOL, 0.3),
        _light('RIM', 'AREA', 180, 30, 3.0, 0.8, WHITE, 1.2),
        _light('BACKGROUND', 'AREA', 0, 5, 2.0, 2.5, WHITE, 0.6, aim='BACKGROUND'),
        _light('ACCENT', 'SPOT', 20, 70, 3.0, 0.1, WARM, 0.3, spot=30.0),
    ]),
    'METALLIC': ("Metallic Product Lighting", "Long strip softboxes for crisp reflection lines", [
        _light('KEY', 'AREA', -75, 10, 2.5, 0.15, WHITE, 1.0, size_y=3.0),
        _light('FILL', 'AREA', 75, 10, 2.5, 0.15, WHITE, 1.0, size_y=3.0),
        _light('ACCENT', 'AREA', 0, 85, 3.0, 3.0, WHITE, 0.6),
        _light('RIM', 'AREA', 180, 15, 3.0, 0.15, COOL, 0.7, size_y=3.0),
    ]),
}


# ---------------------------------------------------------------------------
# Colour grades (Color Balance lift/gamma/gain + saturation + contrast)
# ---------------------------------------------------------------------------

GRADES = {
    'NEUTRAL': ("Neutral", (1, 1, 1), (1, 1, 1), (1, 1, 1), 1.0, 0.0),
    'TEAL_ORANGE': ("Teal & Orange", (0.97, 1.0, 1.04), (1.0, 1.0, 1.0), (1.06, 1.0, 0.92), 1.08, 8.0),
    'WARM_LUXE': ("Warm Luxury", (1.02, 1.0, 0.97), (1.02, 1.0, 0.96), (1.05, 1.02, 0.94), 1.02, 6.0),
    'COOL_TECH': ("Cool Technology", (0.97, 1.0, 1.04), (0.98, 1.0, 1.03), (0.97, 1.0, 1.05), 0.95, 10.0),
    'BLEACH_BYPASS': ("Bleach Bypass", (1, 1, 1), (1, 1, 1), (1.02, 1.02, 1.02), 0.55, 18.0),
    'NOIR': ("Noir Monochrome", (1, 1, 1), (1, 1, 1), (1, 1, 1), 0.0, 20.0),
    'SOFT_PASTEL': ("Soft Pastel", (1.03, 1.02, 1.03), (1.02, 1.0, 1.02), (1.0, 0.99, 1.0), 0.85, -8.0),
    'CINEMATIC_CONTRAST': ("Cinematic Contrast", (0.98, 0.99, 1.01), (1, 1, 1), (1.03, 1.01, 0.98), 1.0, 14.0),
}


# ---------------------------------------------------------------------------
# Shake profiles
# ---------------------------------------------------------------------------
# loc: translation as % of subject radius, rot: degrees, scale: frames per
# noise cycle, depth: octaves, loc_axes / rot_axes: per-axis weights
# (camera local X, Y, Z / pitch, yaw, roll), decay: 'NONE' | 'IMPACT'

SHAKE = {
    'HANDHELD_DOC': ("Handheld Documentary", 0.6, 0.5, 28.0, 2, (1.0, 0.8, 0.5), (1.0, 0.8, 0.6), 'NONE'),
    'ACTION': ("Hollywood Action", 1.5, 1.4, 7.0, 2, (1.0, 1.0, 0.6), (1.0, 1.0, 0.8), 'NONE'),
    'HORROR': ("Horror Suspense", 0.3, 0.8, 3.0, 3, (0.6, 0.6, 0.3), (1.0, 0.7, 1.0), 'NONE'),
    'EXPLOSION': ("Explosion Impact", 4.0, 3.0, 2.0, 2, (1.0, 1.0, 0.8), (1.0, 1.0, 1.0), 'IMPACT'),
    'EARTHQUAKE': ("Earthquake", 2.5, 1.0, 4.0, 3, (1.0, 1.0, 0.4), (0.8, 0.6, 1.0), 'NONE'),
    'WALKING': ("Walking Camera", 1.0, 0.4, 14.0, 1, (0.4, 1.0, 0.2), (0.6, 0.4, 1.0), 'NONE'),
    'RUNNING': ("Running Camera", 2.0, 1.0, 7.0, 2, (0.6, 1.0, 0.4), (1.0, 0.6, 1.0), 'NONE'),
    'SUBTLE': ("Subtle Cinematic Movement", 0.2, 0.15, 60.0, 1, (1.0, 1.0, 0.5), (1.0, 1.0, 0.3), 'NONE'),
    'VEHICLE': ("Vehicle Camera Vibration", 0.4, 0.3, 1.5, 1, (0.5, 1.0, 0.3), (1.0, 0.3, 0.5), 'NONE'),
}


# ---------------------------------------------------------------------------
# Movements (implementation lives in core/animation.py)
# ---------------------------------------------------------------------------

MOVEMENTS = [
    ('DOLLY_IN', "Dolly In", "Rig travels straight towards the subject"),
    ('DOLLY_OUT', "Dolly Out", "Rig travels straight away from the subject"),
    ('TRUCK_LEFT', "Truck Left", "Whole rig slides left; framing travels with it (no pan)"),
    ('TRUCK_RIGHT', "Truck Right", "Whole rig slides right; framing travels with it (no pan)"),
    ('PEDESTAL_UP', "Pedestal Up", "Whole rig rises vertically without tilting"),
    ('PEDESTAL_DOWN', "Pedestal Down", "Whole rig lowers vertically without tilting"),
    ('CRANE_UP', "Crane Up", "Camera rises on a jib arc while staying locked on the subject"),
    ('CRANE_DOWN', "Crane Down", "Camera descends on a jib arc while staying locked on the subject"),
    ('ORBIT_90', "Orbit 90°", "Quarter orbit around the subject"),
    ('ORBIT_180', "Orbit 180°", "Half orbit around the subject"),
    ('ORBIT_360', "Orbit 360°", "Full eased revolution around the subject"),
    ('CIRCULAR', "Circular Orbit", "Constant-speed endless orbit (cyclic F-Curve)"),
    ('ARC', "Arc Movement", "45° arc combined with a gentle push"),
    ('TRACKING', "Tracking Shot", "Rig follows the subject and drifts along its forward axis"),
    ('PUSH_IN', "Push In", "Slow creeping dolly with a slight lens tightening"),
    ('PULL_BACK', "Pull Back", "Dolly out while rising to reveal surroundings"),
    ('REVEAL', "Reveal Shot", "Camera tilts up from the ground while rising onto the subject"),
    ('PARALLAX', "Parallax Movement", "Lateral slide with aim locked so the background shifts"),
    ('FOCUS_PULL', "Focus Pull", "Focus travels from the foreground onto the subject"),
    ('SWEEP', "Camera Sweep", "Fast eased pan that lands on the subject"),
    ('SLOW_ROTATION', "Slow Cinematic Rotation", "Very slow 20° orbit with a subtle push"),
    ('AERIAL', "Aerial Drone Movement", "High descending fly-in that curves around the subject"),
    ('HANDHELD', "Handheld Movement", "Gentle push with organic handheld noise layers"),
    ('STEADICAM', "Steadicam Movement", "Smooth forward glide with a soft floating bob"),
    ('TURNTABLE', "Product Turntable Shot", "Constant-speed seamless 360° loop"),
    ('DOLLY_ZOOM_IN', "Dolly Zoom In (Vertigo)", "Camera pushes in while the lens widens: the subject keeps "
                                                 "its size and the background stretches away"),
    ('DOLLY_ZOOM_OUT', "Dolly Zoom Out (Vertigo)", "Camera pulls back while the lens tightens: the background "
                                                   "rushes in behind a subject that keeps its size"),
]


# ---------------------------------------------------------------------------
# Commercial styles (Product Production Mode)
# ---------------------------------------------------------------------------

COMMERCIAL_STYLES = {
    'LUXURY_AD': {"name": "Luxury Product Advertisement", "shot": 'LUXURY', "lighting": 'LUXURY_PRODUCT',
                  "movement": 'SLOW_ROTATION', "grade": 'WARM_LUXE', "lens_kit": 'PRODUCT_STD',
                  "fx": {"bloom": 0.35, "vignette": 0.35, "halation": 0.0, "streaks": 0.0},
                  "output": 'PRODUCT_COMMERCIAL', "duration": 144},
    'TECH': {"name": "Premium Technology Commercial", "shot": 'PRODUCT_HERO', "lighting": 'PRODUCT_SHOWCASE',
             "movement": 'ARC', "grade": 'COOL_TECH', "lens_kit": 'PRODUCT_STD',
             "fx": {"bloom": 0.25, "vignette": 0.25, "streaks": 0.15}, "output": 'YOUTUBE', "duration": 120},
    'COSMETIC': {"name": "Cosmetic Product Advertisement", "shot": 'BEAUTY', "lighting": 'HIGH_KEY',
                 "movement": 'PUSH_IN', "grade": 'SOFT_PASTEL', "lens_kit": 'PORTRAIT',
                 "fx": {"bloom": 0.3, "vignette": 0.15, "halation": 0.25}, "output": 'INSTAGRAM_REELS',
                 "duration": 120},
    'WATCH': {"name": "Watch Commercial", "shot": 'HERO_DRAMATIC_CU', "lighting": 'DRAMATIC_RIM',
              "movement": 'ORBIT_90', "grade": 'CINEMATIC_CONTRAST', "lens_kit": 'PRODUCT_MACRO',
              "fx": {"streaks": 0.3, "vignette": 0.4, "bloom": 0.2}, "output": 'PRODUCT_COMMERCIAL',
              "duration": 168},
    'AUTOMOTIVE': {"name": "Automotive Commercial", "shot": 'HERO_LOW_FRONT', "lighting": 'AUTOMOTIVE',
                   "movement": 'ARC', "grade": 'TEAL_ORANGE', "lens_kit": 'AUTO_WIDE',
                   "fx": {"streaks": 0.35, "vignette": 0.3, "bloom": 0.15}, "output": 'FILM_PRODUCTION',
                   "duration": 144},
    'JEWELRY': {"name": "Jewelry Photography", "shot": 'MACRO', "lighting": 'METALLIC',
                "movement": 'ORBIT_360', "grade": 'NEUTRAL', "lens_kit": 'PRODUCT_MACRO',
                "fx": {"bloom": 0.4, "streaks": 0.2, "vignette": 0.2}, "output": 'INSTAGRAM_REELS',
                "duration": 192},
    'ELECTRONICS': {"name": "Electronic Product Showcase", "shot": 'THREE_QUARTER', "lighting": 'SOFTBOX_COMMERCIAL',
                    "movement": 'TURNTABLE', "grade": 'COOL_TECH', "lens_kit": 'PRODUCT_STD',
                    "fx": {"bloom": 0.15, "vignette": 0.2}, "output": 'YOUTUBE', "duration": 192},
    'INDUSTRIAL': {"name": "Industrial Product Showcase", "shot": 'HERO_HIGH_3Q', "lighting": 'THREE_POINT',
                   "movement": 'CRANE_UP', "grade": 'CINEMATIC_CONTRAST', "lens_kit": 'AUTO_WIDE',
                   "fx": {"vignette": 0.3}, "output": 'YOUTUBE', "duration": 144},
    'MINIMAL': {"name": "Minimal Product Commercial", "shot": 'MINIMAL', "lighting": 'HIGH_KEY',
                "movement": 'PUSH_IN', "grade": 'NEUTRAL', "lens_kit": 'PRODUCT_STD',
                "fx": {"vignette": 0.1}, "output": 'INSTAGRAM_POST', "duration": 120},
}


# ---------------------------------------------------------------------------
# Output formats
# ---------------------------------------------------------------------------

RESOLUTIONS = {
    'HD': ("1920 x 1080 (Full HD)", 1920, 1080),
    'QHD': ("2560 x 1440 (QHD)", 2560, 1440),
    'UHD': ("3840 x 2160 (4K UHD)", 3840, 2160),
    'VERTICAL': ("1080 x 1920 (Vertical)", 1080, 1920),
    'SQUARE': ("1080 x 1080 (Square)", 1080, 1080),
}

PLATFORMS = {
    'YOUTUBE': ("YouTube", 3840, 2160, 30, "16:9 4K, 30 fps"),
    'YOUTUBE_SHORTS': ("YouTube Shorts", 1080, 1920, 30, "9:16 vertical, 30 fps"),
    'INSTAGRAM_REELS': ("Instagram Reels", 1080, 1920, 30, "9:16 vertical, 30 fps"),
    'INSTAGRAM_POST': ("Instagram Post", 1080, 1080, 30, "1:1 square, 30 fps"),
    'TIKTOK': ("TikTok", 1080, 1920, 30, "9:16 vertical, 30 fps"),
    'PRODUCT_COMMERCIAL': ("Product Commercial", 3840, 2160, 25, "16:9 4K, 25 fps broadcast"),
    'FILM_PRODUCTION': ("Film Production (Scope)", 4096, 1716, 24, "2.39:1 DCI scope, 24 fps"),
}

ASPECT_GUIDES = [
    ('NONE', "None", "No aspect guide"),
    ('2.39', "2.39:1 Scope", "Cinemascope letterbox guide"),
    ('1.85', "1.85:1 Flat", "Theatrical flat guide"),
    ('16:9', "16:9", "HD / UHD broadcast guide"),
    ('4:5', "4:5", "Instagram portrait crop guide"),
    ('1:1', "1:1", "Square crop guide"),
    ('9:16', "9:16", "Vertical short-form crop guide"),
]


# ---------------------------------------------------------------------------
# Built-in preset library (same schema as user JSON presets)
# ---------------------------------------------------------------------------

BUILTIN_LIBRARY = {
    "Product Photography": {"category": 'PRODUCT', "data": {
        "shot_category": 'PRODUCT', "shot_product": 'THREE_QUARTER', "camera_body": 'FULL_FRAME',
        "lighting_preset": 'SOFTBOX_COMMERCIAL', "f_stop": 8.0, "movement": 'TURNTABLE', "grade": 'NEUTRAL'}},
    "Luxury Commercial": {"category": 'PRODUCT', "data": {
        "shot_category": 'PRODUCT', "shot_product": 'LUXURY', "camera_body": 'ARRI_ALEXA_LF',
        "lighting_preset": 'LUXURY_PRODUCT', "f_stop": 4.0, "movement": 'SLOW_ROTATION', "grade": 'WARM_LUXE'}},
    "Automotive Cinematic": {"category": 'PRODUCT', "data": {
        "shot_category": 'HERO', "shot_hero": 'HERO_LOW_FRONT', "camera_body": 'ARRI_ALEXA_MINI',
        "lighting_preset": 'AUTOMOTIVE', "f_stop": 5.6, "movement": 'ARC', "grade": 'TEAL_ORANGE'}},
    "Portrait": {"category": 'FILM', "data": {
        "shot_category": 'FILM', "shot_film": 'CLOSE_UP', "camera_body": 'SONY_VENICE',
        "lighting_preset": 'HOLLYWOOD', "f_stop": 1.8, "movement": 'PUSH_IN', "grade": 'WARM_LUXE'}},
    "Macro": {"category": 'PRODUCT', "data": {
        "shot_category": 'PRODUCT', "shot_product": 'MACRO', "camera_body": 'FULL_FRAME',
        "lighting_preset": 'PRODUCT_SHOWCASE', "f_stop": 5.6, "movement": 'FOCUS_PULL', "grade": 'NEUTRAL'}},
    "Architecture": {"category": 'FILM', "data": {
        "shot_category": 'FILM', "shot_film": 'ESTABLISHING', "camera_body": 'FULL_FRAME',
        "lighting_preset": 'HIGH_KEY', "f_stop": 11.0, "movement": 'PEDESTAL_UP', "grade": 'NEUTRAL'}},
    "Action Film": {"category": 'FILM', "data": {
        "shot_category": 'FILM', "shot_film": 'DYNAMIC_PERSPECTIVE', "camera_body": 'RED_VRAPTOR',
        "lighting_preset": 'DRAMATIC_RIM', "f_stop": 2.8, "movement": 'HANDHELD',
        "shake_profile": 'ACTION', "grade": 'TEAL_ORANGE'}},
    "Horror": {"category": 'FILM', "data": {
        "shot_category": 'FILM', "shot_film": 'DUTCH', "camera_body": 'ARRI_ALEXA_MINI',
        "lighting_preset": 'HORROR', "f_stop": 2.0, "movement": 'PUSH_IN', "shake_profile": 'HORROR',
        "grade": 'BLEACH_BYPASS'}},
    "Sci-Fi": {"category": 'FILM', "data": {
        "shot_category": 'HERO', "shot_hero": 'HERO_WIDE_ENV', "camera_body": 'ARRI_ALEXA_LF',
        "lighting_preset": 'CYBERPUNK', "f_stop": 2.8, "movement": 'AERIAL', "grade": 'COOL_TECH'}},
    "Documentary": {"category": 'FILM', "data": {
        "shot_category": 'FILM', "shot_film": 'MEDIUM', "camera_body": 'SUPER35',
        "lighting_preset": 'THREE_POINT', "f_stop": 4.0, "movement": 'HANDHELD',
        "shake_profile": 'HANDHELD_DOC', "grade": 'NEUTRAL'}},
    "Social Media Content": {"category": 'PRODUCT', "data": {
        "shot_category": 'PRODUCT', "shot_product": 'PRODUCT_HERO', "camera_body": 'BLENDER',
        "lighting_preset": 'PRODUCT_SHOWCASE', "f_stop": 4.0, "movement": 'TURNTABLE',
        "grade": 'CINEMATIC_CONTRAST', "platform": 'TIKTOK'}},
}
