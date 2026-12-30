"""EA FC nation ids -> (display name, flag code).

Flag codes are ISO 3166-1 alpha-2 (lowercase) as used by flagcdn.com, with the
UK home nations using flagcdn's subdivision codes (gb-eng, gb-sct, gb-wls, gb-nir).
The ids were checked against well-known players of each country in FC 26 and FC 27.
"""

NATIONS: dict[int, tuple[str, str]] = {
    1: ("Albania", "al"), 2: ("Andorra", "ad"), 3: ("Armenia", "am"), 4: ("Austria", "at"),
    5: ("Azerbaijan", "az"), 6: ("Belarus", "by"), 7: ("Belgium", "be"), 8: ("Bosnia Herzegovina", "ba"),
    9: ("Bulgaria", "bg"), 10: ("Croatia", "hr"), 11: ("Cyprus", "cy"), 12: ("Czech Republic", "cz"),
    13: ("Denmark", "dk"), 14: ("England", "gb-eng"), 15: ("Montenegro", "me"), 16: ("Faroe Islands", "fo"),
    17: ("Finland", "fi"), 18: ("France", "fr"), 19: ("North Macedonia", "mk"), 20: ("Georgia", "ge"),
    21: ("Germany", "de"), 22: ("Greece", "gr"), 23: ("Hungary", "hu"), 24: ("Iceland", "is"),
    25: ("Republic of Ireland", "ie"), 26: ("Israel", "il"), 27: ("Italy", "it"), 28: ("Latvia", "lv"),
    29: ("Liechtenstein", "li"), 30: ("Lithuania", "lt"), 31: ("Luxembourg", "lu"), 32: ("Malta", "mt"),
    33: ("Moldova", "md"), 34: ("Netherlands", "nl"), 35: ("Northern Ireland", "gb-nir"), 36: ("Norway", "no"),
    37: ("Poland", "pl"), 38: ("Portugal", "pt"), 39: ("Romania", "ro"), 40: ("Russia", "ru"),
    41: ("San Marino", "sm"), 42: ("Scotland", "gb-sct"), 43: ("Slovakia", "sk"), 44: ("Slovenia", "si"),
    45: ("Spain", "es"), 46: ("Sweden", "se"), 47: ("Switzerland", "ch"), 48: ("Turkey", "tr"),
    49: ("Ukraine", "ua"), 50: ("Wales", "gb-wls"), 51: ("Serbia", "rs"), 52: ("Argentina", "ar"),
    53: ("Bolivia", "bo"), 54: ("Brazil", "br"), 55: ("Chile", "cl"), 56: ("Colombia", "co"),
    57: ("Ecuador", "ec"), 58: ("Paraguay", "py"), 59: ("Peru", "pe"), 60: ("Uruguay", "uy"),
    61: ("Venezuela", "ve"), 62: ("Anguilla", "ai"), 63: ("Antigua and Barbuda", "ag"), 64: ("Aruba", "aw"),
    65: ("Bahamas", "bs"), 66: ("Barbados", "bb"), 67: ("Belize", "bz"), 68: ("Bermuda", "bm"),
    69: ("British Virgin Islands", "vg"), 70: ("Canada", "ca"), 71: ("Cayman Islands", "ky"),
    72: ("Costa Rica", "cr"), 73: ("Cuba", "cu"), 74: ("Dominica", "dm"), 76: ("El Salvador", "sv"),
    77: ("Grenada", "gd"), 78: ("Guatemala", "gt"), 79: ("Guyana", "gy"), 80: ("Haiti", "ht"),
    81: ("Honduras", "hn"), 82: ("Jamaica", "jm"), 83: ("Mexico", "mx"), 84: ("Montserrat", "ms"),
    85: ("Curaçao", "cw"), 86: ("Nicaragua", "ni"), 87: ("Panama", "pa"), 88: ("Puerto Rico", "pr"),
    89: ("St Kitts and Nevis", "kn"), 90: ("St Lucia", "lc"), 91: ("St Vincent and the Grenadines", "vc"),
    92: ("Suriname", "sr"), 93: ("Trinidad and Tobago", "tt"), 94: ("Turks and Caicos Islands", "tc"),
    95: ("United States", "us"), 96: ("US Virgin Islands", "vi"), 97: ("Algeria", "dz"), 98: ("Angola", "ao"),
    99: ("Benin", "bj"), 100: ("Botswana", "bw"), 101: ("Burkina Faso", "bf"), 102: ("Burundi", "bi"),
    103: ("Cameroon", "cm"), 104: ("Cape Verde", "cv"), 105: ("Central African Republic", "cf"),
    106: ("Chad", "td"), 107: ("Congo", "cg"), 108: ("Ivory Coast", "ci"), 109: ("Djibouti", "dj"),
    110: ("DR Congo", "cd"), 111: ("Egypt", "eg"), 112: ("Equatorial Guinea", "gq"), 113: ("Eritrea", "er"),
    114: ("Ethiopia", "et"), 115: ("Gabon", "ga"), 116: ("Gambia", "gm"), 117: ("Ghana", "gh"),
    118: ("Guinea", "gn"), 119: ("Guinea-Bissau", "gw"), 120: ("Kenya", "ke"), 121: ("Lesotho", "ls"),
    122: ("Liberia", "lr"), 123: ("Libya", "ly"), 124: ("Madagascar", "mg"), 125: ("Malawi", "mw"),
    126: ("Mali", "ml"), 127: ("Mauritania", "mr"), 128: ("Mauritius", "mu"), 129: ("Morocco", "ma"),
    130: ("Mozambique", "mz"), 131: ("Namibia", "na"), 132: ("Niger", "ne"), 133: ("Nigeria", "ng"),
    134: ("Rwanda", "rw"), 135: ("São Tomé and Príncipe", "st"), 136: ("Senegal", "sn"),
    137: ("Seychelles", "sc"), 138: ("Sierra Leone", "sl"), 139: ("Somalia", "so"), 140: ("South Africa", "za"),
    141: ("Sudan", "sd"), 142: ("Eswatini", "sz"), 143: ("Tanzania", "tz"), 144: ("Togo", "tg"),
    145: ("Tunisia", "tn"), 146: ("Uganda", "ug"), 147: ("Zambia", "zm"), 148: ("Zimbabwe", "zw"),
    149: ("Afghanistan", "af"), 150: ("Bahrain", "bh"), 151: ("Bangladesh", "bd"), 152: ("Bhutan", "bt"),
    153: ("Brunei", "bn"), 154: ("Cambodia", "kh"), 155: ("China PR", "cn"), 157: ("Guam", "gu"),
    158: ("Hong Kong", "hk"), 159: ("India", "in"), 160: ("Indonesia", "id"), 161: ("Iran", "ir"),
    162: ("Iraq", "iq"), 163: ("Japan", "jp"), 164: ("Jordan", "jo"), 165: ("Kazakhstan", "kz"),
    166: ("North Korea", "kp"), 167: ("South Korea", "kr"), 168: ("Kuwait", "kw"), 169: ("Kyrgyzstan", "kg"),
    170: ("Laos", "la"), 171: ("Lebanon", "lb"), 172: ("Macau", "mo"), 173: ("Malaysia", "my"),
    174: ("Maldives", "mv"), 175: ("Mongolia", "mn"), 176: ("Myanmar", "mm"), 177: ("Nepal", "np"),
    178: ("Oman", "om"), 179: ("Pakistan", "pk"), 180: ("Palestine", "ps"), 181: ("Philippines", "ph"),
    182: ("Qatar", "qa"), 183: ("Saudi Arabia", "sa"), 184: ("Singapore", "sg"), 185: ("Sri Lanka", "lk"),
    186: ("Syria", "sy"), 187: ("Tajikistan", "tj"), 188: ("Thailand", "th"), 189: ("Turkmenistan", "tm"),
    190: ("UAE", "ae"), 191: ("Uzbekistan", "uz"), 192: ("Vietnam", "vn"), 193: ("Yemen", "ye"),
    194: ("American Samoa", "as"), 195: ("Australia", "au"), 196: ("Cook Islands", "ck"), 197: ("Fiji", "fj"),
    198: ("New Zealand", "nz"), 199: ("Papua New Guinea", "pg"), 200: ("Samoa", "ws"),
    201: ("Solomon Islands", "sb"), 202: ("Tahiti", "pf"), 203: ("Tonga", "to"), 204: ("Vanuatu", "vu"),
    205: ("Gibraltar", "gi"), 206: ("Greenland", "gl"), 207: ("Dominican Republic", "do"),
    208: ("Estonia", "ee"), 212: ("Timor-Leste", "tl"), 213: ("Chinese Taipei", "tw"), 214: ("Comoros", "km"),
    215: ("New Caledonia", "nc"), 218: ("South Sudan", "ss"), 219: ("Kosovo", "xk"),
}


def nation_for(nation_id: int | None) -> tuple[str | None, str | None]:
    return NATIONS.get(nation_id, (None, None))
