#!/usr/bin/env python3
"""The names over London's shop fronts: chains and brands get names made up for Bikar.

    python3 tools/london/shop_names.py          # rename the chains in london-detail.json as it stands
    python3 tools/london/shop_names.py --check  # list what would change, and any brand OpenStreetMap tags that isn't here

Bikar's rule (AGENTS.md, "Rules for content") is that brands are made up: never a real brand's name, logo or look. The
city's data (detail.py, from OpenStreetMap) names every shop, pub and café by its sign, so every chain and every brand
there (OpenStreetMap's `brand` tags, and the labels it doesn't tag) is given an invented name of the same trade below,
each chain the same one wherever it trades. Local shops, pubs and cafés keep their own names: they're places, like the
streets. The chains' colours are London's building kit's (Maps/london/city-kit.json, `fascia.chains`,
by the invented name).

detail.py calls `invent` on every shop's label, so a new download keeps the invented names; `--check` says which
brand-tagged shops it doesn't know, to add here. Only the names change: every front stays where it was."""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
DETAIL = os.path.join(ROOT, 'Cities/London/london-detail.json')

# The label in the data (as detail.py keeps it) and the name over the door. The first block are the chains whose
# colours the building kit gives (fascia.chains); the rest take their trade's colours.
INVENTED = {
    'Crest of London': 'Bell & Bus Souvenirs',
    # Grocers and corner shops
    'Tesco': 'Freewheel Foods',
    'Tesco Express': 'Freewheel Express',
    "Sainsbury's Local": 'Larkspur Local',
    'Waitrose': 'Hedgerow Market',
    'Little Waitrose': 'Little Hedgerow',
    'Co-op Food': 'Bunch Grocers',
    'Co-op Minories': 'Bunch Grocers Minories',
    'M&S Foodhall': 'Marlowe & Finch Foodhall',
    'M&S Simply Food': 'Marlowe & Finch Food',
    'Costcutter': 'Quick Release',
    'Londis': 'Handlebar Stores',
    # Coffee, sandwiches and bakers
    'Pret A Manger': 'Saddlebag Sandwiches',
    'Costa': 'Spokesmith Coffee',
    'Starbucks': 'Slipstream Coffee',
    'Caffè Nero': 'Café Gruppetto',
    'Black Sheep Coffee': 'Lanterne Rouge Coffee',
    'Greggs': 'Puncture Pies',
    'Wafflemeister': 'Wheelsucker Waffles',
    "GAIL's": 'Cog & Crumb',
    # Fast food and restaurants
    "McDonald's": 'Big Ring Burgers',
    'Burger King': 'Flamme Rouge Grill',
    'Pizza Hut': 'Domestique Pizza',
    "Nando's": 'Pico Pollo',
    'itsu': 'Bento Velo',
    'Wasabi': 'Rice Rocket',
    'LEON': 'Sunny Side Kitchen',
    # Banks, building society and bookmaker
    'Metro Bank': 'Granite Bank',
    'HSBC UK': 'Harbourline Bank',
    'Lloyds Bank': 'Oakmere Bank',
    'NatWest': 'Kestrel Bank',
    'Santander': 'Saltmarsh Bank',
    'Nationwide': 'Tandem Building Society',
    'Ladbrokes': 'Photo Finish Bets',
    # Chemists, opticians, health food, books, stationery, post
    'Boots': 'Bidon & Co. Chemists',
    'Superdrug': 'Pick-Me-Up Pharmacy',
    'Specsavers': 'Eyes on the Road',
    'Holland & Barrett': 'Nuts & Bolts Wholefoods',
    'Waterstones': 'Page & Pannier',
    'Ryman': 'Paperclip & Co',
    'Strand Post Office': 'Pigeon Post',

    # Clothes, shoes and bags
    '& Other Stories': 'Thistle & Thread',
    '66 North': 'Northfell',
    'Abercrombie & Fitch': 'Ashcombe & Pell',
    'Accessorize': 'Trinket Lane',
    'Adidas': 'Kickstand Sports',
    'Aldo': 'Stepwise Shoes',
    'AllSaints': 'Ravenhall',
    'alo': 'Lumen Yoga',
    'Anthropologie': 'Wren & Willow',
    'Antler': 'Roamwell Luggage',
    "Arc'teryx": 'Scree Line Outdoor',
    'Armani Exchange': 'Vetrano',
    'ASICS': 'Stride Lab',
    'Barbour': 'Waxwell',
    'Barker': 'Cobble & Last',
    'Bimba y Lola': 'Lunita',
    'BOGGI Milano': 'Sartoria Corso',
    'Calvin Klein': 'Corin Vale',
    'Camper': 'Wanderfoot',
    'Canada Goose': 'Polar Parka Co.',
    'Charles Tyrwhitt': 'Hartley & Crisp',
    "Church's": 'Welted & Co.',
    'Coach': 'Clasp & Co.',
    'Coccinelle': 'Libellula',
    'COS': 'Plainweave',
    'Ecco': 'Northstep Shoes',
    'Elliot Rhodes': 'Buckle & Strap',
    'Foot Locker': 'Sole Sprint',
    'GANT': 'Harbour Prep',
    'Gerard Darel': 'Maison Delphe',
    'Guess': 'Wildcard Denim',
    'Gymshark': 'Barbell Club',
    'H&M': 'Threadwell',
    'H&M HOME': 'Threadwell Home',
    'Hackett London': 'Bridle & Co. London',
    'Hobbs': 'Elder & Rose',
    'Hoff': 'Ruta Shoes',
    'Hugo Boss': 'Grafton Tailors',
    'Intimissimi': 'Velluto',
    'Jigsaw': 'Tessellate',
    'Joseph': 'Ottoline',
    'Karl Lagerfeld': 'Atelier Noir',
    'Kate Spade New York': 'Daisy Dash',
    'Lacoste': 'Fairway Polo',
    'Laird Hatters': 'Brimful Hats',
    "Levi's": 'Indigo Lane Denim',
    'Longchamp': 'Folio Paris',
    'Luisa Spagnoli': 'Bianca Fiore',
    'Lululemon': 'Asana Wear',
    'Maje': 'Mirelle',
    'Manière de Voir': 'Façon de Faire',
    'Marc Jacobs': 'Marlo Jade',
    'Massimo Dutti': 'Fabio Vento',
    'MAX&Co.': 'Vela&Co.',
    'Michael Kors': 'Mira Kane',
    'Mountain Warehouse': 'Col & Crag Outdoors',
    'Mulberry': 'Greengage',
    'N. Peal': 'Cashmere Cove',
    'New Balance': 'Even Keel Sneakers',
    'Next': 'Northbound',
    'Nike': 'Fast Lane Sport',
    'Onitsuka': 'Kaze Runners',
    'Oysho': 'Siesta',
    'Paul & Shark': 'Pike & Marlin',
    'Penguin': 'Puffin & Co.',
    'Pikolinos': 'Suela Shoes',
    'Piquadro': 'Cartella',
    'Polène': 'Galet Paris',
    'Primark': 'Thrift Street',
    'Puma': 'Dashwood Sport',
    'rag & bone': 'patch & pin',
    'Reiss': 'Rowan & Reed',
    'Rodd & Gunn': 'Tide & Tussock',
    'Russell & Bromley': 'Hollis & Grange',
    'Samsonite': 'Trundle Cases',
    'Sandro': 'Maison Arlo',
    'Shackleton': 'Polar Expedition Co.',
    'Skims': 'Smooth Lines',
    'Smart Turnout': 'Dapper & Dash',
    'Sunglass Hut': 'Shades Shack',
    'Superdry': 'Overcast & Co.',
    'Theory': 'Axiom',
    'Tommy Hilfiger': 'Bay & Mast',
    'Tumi': 'Ironbound',
    'Vilebrequin': 'Riviera Swim',
    'Weekday': 'Off Duty',
    'Zara': 'Zephyr',
    # Watches and jewellers
    'Breitling': 'Contrail Watches',
    'Frey Wille': 'Enamel & Gold',
    'Longines': 'Sandglass & Co.',
    'Mappin & Webb': 'Garland & Brook',
    'Mouawad': 'Solitaire House',
    'Nomination': 'Charmlink',
    'Omega': 'Meridian Time',
    'Pandora': 'Silverbell Charms',
    'Swarovski': 'Prism & Spark',
    'Swatch': 'Tick Tock Shop',
    'TAG Heuer': 'Chrono Lap',
    'Watches of Switzerland': 'Escapement Watches',
    # Beauty, scent and bath
    'Aesop': 'Sorrel Apothecary',
    'Arabian Oud': 'Saffron Smoke',
    'Creed': 'Ambergris & Oak',
    'Inglot': 'Pigment Bar',
    'Jo Malone': 'Fig & Fern',
    "Kiehl's": 'Herbarium',
    'KIKO Milano': 'Rosetta Milano',
    'Molton Brown': 'Amber & Ash',
    'Neom': 'Stillwater Wellbeing',
    'Penhaligon’s': 'Pomander & Co.',
    'Rituals': 'Daily Calm',
    'Santa Maria Novella': 'Officina San Lucio',
    'The Body Shop': 'Suds & Sprig',
    'True Grace': 'Candlewick & Co.',
    # Sweets, tea and chocolate
    "Ben's Cookies": 'Cookie Climb',
    'Buns From Home': 'Bun Voyage',
    'Godiva': 'Cocoa Contessa',
    'Laduree': 'Pastel Patisserie',
    'Lindt': 'Alpine Cocoa',
    'Läderach': 'Kakaohaus',
    'Minamoto Kitchoan': 'Wagashi House',
    'Ole & Steen': 'Birch & Barley Bakers',
    'Venchi': 'Cacao Vento',
    'Whittard of Chelsea': 'Kettle & Caddy',
    # Home, toys, music, phones, travel and the rest
    'Activate': 'Arcade Rush',
    'Build-A-Bear Workshop': 'Patchwork Bears',
    'Disney Store': 'Storybook Toys',
    'Dyson': 'Breezeway Home',
    'EE': 'Five Bars Mobile',
    'Hard Rock Cafe shop': 'Loud Note Shop',
    'Headmasters': 'Fringe Benefits',
    'HMV': 'Needle Drop Records',
    'Loaf': 'Lazy Sunday Home',
    'Lotus': 'Hairpin Motors',
    'MG Motor UK': 'Cog Motors UK',
    'Miele': 'Hausmann Appliances',
    'O2': 'Whistle Mobile',
    'Oliver Bonas': 'Magpie & Moth',
    'Porsche Centre Mayfair': 'Velocità Centre Mayfair',
    'Robert Dyas': 'Spanner & Sons',
    'Rush Hair': 'Snip & Style',
    'Stanley Gibbons': 'Penny Black Philately',
    'Techno Gym': 'Turbo Trainer Fitness',
    "Ted's Grooming Room": 'Bristle & Blade',
    'Three.': 'Hotspot Mobile',
    'Topps Tiles': 'Grout & About',
    'Travelbag': 'Faraway Travel',
    'Victorinox': 'Alpine Blade',
    'Vodafone': 'Dial Tone Mobile',
    # Cafés
    'AMT Coffee': 'Platform Coffee',
    'Blank Street Coffee': 'Sidecar Coffee',
    'Caffe Concerto': 'Caffè Sinfonia',
    'Caffé Concerto': 'Caffè Sinfonia',
    'Grand Caffe Concerto': 'Grand Caffè Sinfonia',
    'Carpo': 'Pistachio & Pecan',
    'Coffee & Real eating co.': 'Bean & Bite Co.',
    'Half Million Coffee Shop': 'Hundred Miles Coffee',
    'Hello Boba': 'Bubble Bend',
    'Joe & The Juice': 'Squeeze & Sip',
    'Kahve Dünyası': 'Kahve Köşesi',
    "L'Eto": 'Café Lune',
    'Le Cafe Robuchon': 'Le Café Doré',
    # Restaurants, bars and fast food
    '500 Degrees': 'Hot Stone Pizza',
    'Angus Steak Houses': 'Highland Grill',
    'Aubaine': 'Belle Journée',
    'Bella Italia': 'Trattoria Felice',
    'Benihana': 'Teppan Taiko',
    'Black Tap': 'Milkshake Mile',
    'Burger & Lobster': 'Bun & Claw',
    'Carlo Cicchetti': 'Piccoli Piatti',
    'Cicchetti': 'Piccoli Piatti',
    'Caviar House & Prunier': 'Sturgeon & Pearl',
    'Chino Latino': 'Lima Lantern',
    'Chokhi Dhani': 'Spice Caravan',
    'Crosstown': 'Ring Road Doughnuts',
    'Dinner by Heston Blumenthal': 'Supper by the Park',
    'Farmer J': 'Harvest Bowl',
    'Flat Iron Clapham': 'Skillet Steak Clapham',
    "Frankie & Benny's": "Mamma Rosa's",
    'Hard Rock Cafe': 'Loud Note Diner',
    'Hawksmoor': 'Ember Steakhouse',
    'Krispy Kreme': 'Sprinkle Sprint',
    'Marugame Udon': 'Udon Dash',
    'Oche': 'Double Top Darts',
    'Patara - Oxford Circus': 'Siam Lily - Oxford Circus',
    'Pitaya': 'Tapioca Tour',
    'PizzaExpress': 'Pizza Velo',
    'SushiDog': 'Roll Call Sushi',
    'The Real Greek': 'Taverna Kyma',
    'The Slug and Lettuce': 'The Fox and Fiddle',
    'Tops Pizza': 'Crankset Pizza',
    'Tortilla': 'Burrito Breakaway',
    'Yolk': 'Scramble',
    'Zizzi': 'Lucca',
    # The West End's and Regent's Park's
    'Apple Store': 'Orchard Electronics',
    'Arket': 'Ledger & Loom',
    'Belstaff': 'Wax Jacket Co.',
    'Bershka': 'Bolt Street',
    'Boots Opticians': 'Clear View Opticians',
    'Boulebar South Bank': 'Jack Ball Bar South Bank',
    'Boutique Shelter': 'Hearth Charity Boutique',
    'Boux Avenue': 'Silk Lane',
    'Burberry': 'Thornbury',
    'Calzedonia': 'Calza Bella',
    'Clarks': 'Cobble & Last',
    'Coutts & Co': 'Aldwych Private Bank',
    'Ducati London': 'Redline Motorcycles London',
    'Flight Centre': 'Tailwind Travel',
    'French Connection': 'Paris Junction',
    'Gaucho': 'Pampas Grill',
    'Geox': 'Breathe Shoes',
    'H.Samuel': 'Gemstone & Sons',
    'HSS Hire': 'Toolbox Hire',
    'Hamleys': 'Wonderwheel Toys',
    'Heytea': 'Cloud Leaf Tea',
    'Hollister': 'Surfside Supply',
    'JD Sports': 'Podium Sports',
    'Jack & Jones': 'Denim & Dash',
    'Kurt Geiger': 'Stiletto Row',
    'London Camera Exchange': 'Shutter Exchange',
    'Lush': 'Lather & Bloom',
    'Majestic': 'Cellar Door Wines',
    'Moss': 'Lapel & Cuff',
    'Nero Express': 'Gruppetto Express',
    'Notes': 'Tasting Room Coffee',
    'Pop Mart': 'Blind Box',
    'Prezzo': 'Trattoria Ruota',
    'Redemption Roasters': 'Second Wind Roasters',
    'River Island': 'Delta Isle',
    'Sally Beauty': 'Salon Supply',
    'Scribbler': 'Doodle Cards',
    'Skechers': 'Easy Stride',
    'Slug and Lettuce': 'The Fox and Fiddle',
    'Stradivarius': 'Violetta',
    'Subway': 'Long Roll Subs',
    'T4 Tea For U': 'Pearl Tea Time',
    'TK Maxx': 'Bargain Peloton',
    'The Perfume Shop': 'Scent Atelier',
    'Timpson': 'Key & Heel',
    "Tod's": 'Pebble Loafers',
    'Tory Burch': 'Hamptons & Bow',
    'Under Armour': 'Overdrive Athletic',
    'Uniqlo': 'Basics Ichiban',
    'Urban Outfitters': 'City Kit Outfitters',
    'Virgin Money': 'Tandem Money',
    'WHSmith': 'Paper Peloton',
    'Wahaca': 'Taqueria Tres',
    # The City Loop's
    'Café Rouge': 'Café Vermillon',
    'Farmer. J': 'Harvest Bowl',
    'Five Guys': 'Six Spoke Burgers',
    'Franco Manca': 'Lievito Pizza',
    'Go Outdoors Express': 'Trailhead Express',
    'Gourmet Burger Kitchen': 'Brioche Burger Kitchen',
    'Paul': 'Boulangerie Lucien',
    'Space NK': 'Cosmos Apothecary',
    'Starbucks Coffee': 'Slipstream Coffee',
    'Wagamama': 'Ramen Rouleur',
    'YO! Sushi': 'Kaiten Kitchen',
    "All Bar One": "Long Table Bar",
    "Bank of Beirut": "Cedar Bank",
    "Barclays": "Thamesbridge Bank",
    "Be At One Monument": "Last Orders Monument",
    "Betfred": "Photo Finish Bets",
    "Caravan": "Wayfarer Kitchen",
    "Card Factory": "Card Corner",
    "Chicken Cottage": "Coop & Crumb",
    "Chilango": "Salsa Sprint",
    "Chipotle": "Ancho Grill",
    "Coral": "Long Odds",
    "Costa Coffee": "Spokesmith Coffee",
    "Cubitts": "Lens & Lattice",
    "Daunt Books": "Dog-Ear Books",
    "Domino's": "Double Six Pizza",
    "Evans Cycles": "Chainring Cycles",
    "FCB Coffee": "Platform Brew",
    "Flat Iron": "Skillet Steak",
    "Fraser Hart": "Carat & Clasp",
    "Halifax": "Northgate Building Society",
    "Harris + Hoole": "Hearth + Bean",
    "Hermès": "Maison Selle",
    "Homeslice": "Wide Wedge Pizza",
    "Hotel Chocolat": "Cocoa Lodge",
    "Karen Millen": "Atelier Wren",
    "Kiss the Hippo": "Paddle Roasters",
    "Leightons": "Clearsight Opticians",
    "Lola's Cupcakes": "Dot's Cupcakes",
    "Louis Vuitton": "Maison Valise",
    "Mail Boxes Etc.": "Parcel Post & Print",
    "Moss Bros": "Lapel & Cuff",
    "Nespresso": "Capsule Café",
    "Café Nespresso": "Capsule Café",
    "Oasis": "Mirage",
    "One Stop": "Pit Stop Shop",
    "Paddy Power": "Lucky Sprint Bets",
    "Phase Eight": "Seventh Season",
    "Pitcher and Piano": "Jug and Fiddle",
    "Pizza Pilgrims": "Wayfarer Pizza",
    "Poke House": "Bowl & Bay",
    "Popeyes": "Bayou Fried Chicken",
    "Pure": "Clean Plate",
    "Richer Sounds": "Treble & Bass",
    "Rosa's Thai Cafe": "Mali's Thai Café",
    "Runners Need": "Stride Store",
    "Screwfix": "Bolt & Bracket",
    "Screwfix City": "Bolt & Bracket City",
    "Shake Shack": "Malt & Bun",
    "Simmons": "Tipsy Teacup Bar",
    "Snappy Snaps": "Quick Shutter",
    "Snow+Rock": "Piste & Peak",
    "TSB": "Townsend Savings Bank",
    "The Ivy": "The Wisteria",
    "Tossed": "Leaf & Toss",
    "Bagel Factory": "Roll With It Bagels",
    "Black & Blue": "Char & Ember",
    "Cakes & Bubbles by Albert Adrià": "Corks & Crumbs",
    "Carvela": "Heel & Toe",
    "Fanatics Collectibles": "Matchday Keepsakes",
    "Ferrari": "Scuderia Pedale",
    "NBA Store": "Rim & Backboard",
    "Steve Madden": "Maddox Row Shoes",
    "Trailfinders": "Far Horizon Travel",
    "vuori": "Tidewell",
    "Dirty Martini Minories": "Shaken Spoke Minories",
    "Dirty Martini St. Pauls": "Shaken Spoke St. Pauls",
    "London Grind": "Morning Watts",
    "Soho Coffee Co.": "Neutral Zone Coffee",
    "David Clulow": "Fairweather Eyewear",
    "Hawes & Curtis": "Harcourt & Lisle",
    "Roderick Charles": "Alder & Crewe",
    "Thai Square": "Lotus Square",
    "Mappin Webb": "Marlow & Tarn",
    "Wrap It Up": "Roll Out Wraps",
    "Cards Galore": "Heaps of Cards",
    "Hobs": "Print Shed",
    "Oliver Brown": "Linden Grey",
    "Planet of the Grapes": "Grape Escape",
    "John Henric": "Anders Holm",
    "iStore": "Gadget Corner",
    "The Color Company": "Four Ink Print",
    "Shanghai Commercial Bank": "Lantern Quay Bank",
    "Ghana International Bank": "Goldcrest Bank",
    "The Wolseley": "The Belvoir",
    "Hatchards": "Quill & Spine",
    "Bleecker": "Butcher Block Burgers",
    "Nusa Kitchen": "Ladle & Bowl",
    "Sweet Express": "Sugar Sprint",
    "West One Bathrooms": "Taps & Tiles",
    # Ones OpenStreetMap doesn't tag as brands: a brand on the sign, or a name with several branches
    "Gelateria Carte d'Or": "Gelateria Giro d'Oro",
    "ATS Bullion": "Ingot & Scale",
    "B Bagel": "Bagel Bidon",
    "Boqueria": "Mercado Rojo",
    "Bread street kitchen": "Bread Street Larder",
    "Dion": "Coupe & Cork",
    "Haz Café & Restaurant": "Meze Mile Café & Restaurant",
    "Hyatt Pharmacy": "Hollis Pharmacy",
    "LASSCO": "Lantern Salvage",
    "Moxon's": "Tidemark Fish",
    "Savoy Taylors Guild": "Chalk & Thimble",
    "Sole Trader": "Tongue & Lace",
    "The Alchemist": "The Bubbling Flask",
    "The Port House": "The Cork Cellar",
    "The Roasting Plant Coffeeshop": "The Bean Machine Coffeeshop",
    "Tian Tian Market 天天超市": "Morning Star Market",
    "Vashi": "Facet & Flame",
}

# Bus stops named after a shop, a restaurant or a coach line: the stop keeps its street.
STOPS = {
    'Conduit Street / Hamleys Toy': 'Conduit Street',
    'Beak Street / Hamleys Toy': 'Beak Street',
    'Old Park Lane / Hard Rock Cafe': 'Old Park Lane',
    'Victoria Station Oxford Tube': 'Victoria Station',
}

# Shops OpenStreetMap tags with a brand that keep their names: pubs, whose own names aren't their owners' brands.
KEEP = {'Lyceum Tavern', 'Masons Arms', 'Rose & Crown', 'Silver Cross', 'The Benjamin Franklin', 'The Clarence',
        'The Coal Hole', 'The Red Lion', 'The Victoria', 'City Of Quebec', 'Spread Eagle', "St Stephen's Tavern",
        'The Leicester Arms', 'The Shakespeare', 'The Wellington', 'Rosslyn', 'Sugar Loaf', 'The Barrowboy & Banker',
        'The Chamberlain', 'The Counting House', 'The Hydrant', 'The Monument', 'The Pommelers Rest', 'The Sun Wharf', 'The Vintry'}


def invent(label, tags=None, unknown=None):
    """The name over the door for a shop the data labels `label`: its invented name if it's a chain or a brand, else
    its own. A brand-tagged shop that's in neither list goes into `unknown` (a set), for the check."""
    name = ' '.join((label or '').split())
    if name in INVENTED:
        return INVENTED[name]
    if unknown is not None and tags and (tags.get('brand') or tags.get('brand:wikidata')) and name not in KEEP:
        unknown.add(name)
    return name


def main():
    check = '--check' in sys.argv
    with open(DETAIL, encoding='utf-8') as f:
        doc = json.load(f)
    names = doc['names']
    # Which names the shops use, and which anything else does (bus stops, docks, statues keep theirs).
    by_shops = {int(s[5]) for s in doc['shops'] if int(s[5]) >= 0}
    others = {int(e[3]) for key in ('stops', 'hire', 'statues') for e in doc[key] if len(e) > 3 and int(e[3]) >= 0}
    changes = {}
    for i in sorted(by_shops):
        new = invent(names[i])
        if new != names[i]:
            changes[i] = new
    stops = {i: STOPS[names[i]] for i in {int(e[3]) for e in doc['stops'] if len(e) > 3 and int(e[3]) >= 0} if names[i] in STOPS}
    for i, new in stops.items():
        print(f'  {names[i]} (stop) -> {new}')
    for i, new in sorted(changes.items(), key=lambda kv: names[kv[0]].lower()):
        print(f'  {names[i]} -> {new}')
    lengths = [n for n in INVENTED.values() if len(n) > 30]
    if lengths:
        print(f'over 30 characters (detail.py cuts them): {lengths}')
    print(f'{len(changes)} names to change, {len(set(changes.values()))} invented')
    if check:
        return
    # Rewrite the names: a shop's name changes in place unless something else shares it, then the shop gets its own.
    # Two labels of one chain become one name, and a name no one uses any more is dropped.
    table = [stops.get(i, n) for i, n in enumerate(names)]
    for i, new in changes.items():
        if i in others:
            table.append(new)
            for s in doc['shops']:
                if int(s[5]) == i:
                    s[5] = len(table) - 1
        else:
            table[i] = new
    keep, order = {}, []
    for key, at in (('stops', 3), ('hire', 3), ('statues', 3), ('shops', 5)):
        for e in doc[key]:
            if len(e) > at and int(e[at]) >= 0:
                s = table[int(e[at])]
                if s not in keep:
                    keep[s] = len(order)
                    order.append(s)
    # Keep the old order for the names that stay, so the file changes no more than it must.
    order = sorted(order, key=lambda s: min(i for i, t in enumerate(table) if t == s))
    index = {s: i for i, s in enumerate(order)}
    for key, at in (('stops', 3), ('hire', 3), ('statues', 3), ('shops', 5)):
        for e in doc[key]:
            if len(e) > at and int(e[at]) >= 0:
                e[at] = index[table[int(e[at])]]
    doc['names'] = order
    with open(DETAIL, 'w', encoding='utf-8') as f:
        json.dump(doc, f, separators=(',', ':'), ensure_ascii=False)
    print(f'wrote {os.path.relpath(DETAIL, ROOT)}: {len(names)} names, now {len(order)}')


if __name__ == '__main__':
    main()
