"""Demo listings. Prices are rupees, converted to the store's USD base on import."""

# Design, department shelf, title, material, fit or dimensions, INR price, distinctive detail.
CLOTHES = [
    ("crew", "T-Shirts", "Everyday Crew Neck T-Shirt", "Combed cotton", "Regular", 240, "Soft ribbed neckline"),
    ("vtee", "T-Shirts", "V-Neck T-Shirt", "Cotton jersey", "Slim", 280, "Shallow V neckline"),
    ("oversized", "T-Shirts", "Oversized Drop Shoulder T-Shirt", "Heavy cotton", "Oversized", 400, "Wide sleeves with dropped seams"),
    ("stripe", "T-Shirts", "Breton Stripe T-Shirt", "Cotton jersey", "Relaxed", 360, "Horizontal ivory stripes"),
    ("polo", "T-Shirts", "Everyday Polo T-Shirt", "Cotton piqué", "Regular", 480, "Two-button collar"),
    ("henley", "T-Shirts", "Long Sleeve Henley T-Shirt", "Cotton slub", "Regular", 440, "Three-button placket"),
    ("tank", "Vests", "Sleeveless Tank Top", "Rib knit cotton", "Fitted", 160, "Bound armholes"),
    ("shirt", "Casual Shirts", "Casual Cotton Shirt", "Cotton poplin", "Regular", 600, "Chest pocket and button cuffs"),
    ("check", "Casual Shirts", "Checked Weekend Shirt", "Brushed cotton", "Relaxed", 720, "Woven windowpane checks"),
    ("camp", "Casual Shirts", "Summer Camp Collar Shirt", "Linen blend", "Boxy", 680, "Open collar and short sleeves"),
    ("kurta", "Kurtas", "Men’s Everyday Short Kurta", "Cotton cambric", "Straight", 520, "Band collar and side vents"),
    ("kurti", "Kurtis", "Women’s A-Line Kurti", "Cotton voile", "A-line", 480, "Contrast embroidered neckline"),
    ("printed", "Kurtis", "Block Print Long Kurti", "Cotton cambric", "Straight", 640, "Repeating floral motif"),
    ("dress", "Dresses", "Cotton Day Dress", "Cotton poplin", "Flared", 800, "Gathered waist and side pockets"),
    ("skirt", "Skirts", "Pleated Midi Skirt", "Viscose blend", "Flared", 600, "Elastic back waistband"),
    ("dupatta", "Dupattas", "Woven Border Dupatta", "Cotton voile", "2.2 m × 85 cm", 240, "Contrast ends with tassels"),
    ("saree", "Sarees", "Everyday Border Saree", "Cotton blend", "5.5 m × 1.1 m", 880, "Woven border, without blouse piece"),
    ("chinos", "Trousers", "Stretch Chino Pants", "Cotton twill", "Straight", 880, "Slanted front pockets"),
    ("formal", "Trousers", "Office Formal Trousers", "Viscose blend", "Tapered", 1080, "Pressed front crease"),
    ("cargo", "Cargo Pants", "Utility Cargo Pants", "Cotton ripstop", "Relaxed", 1000, "Two flap cargo pockets"),
    ("jeans", "Denim", "Everyday Straight Jeans", "Stretch denim", "Straight", 1120, "Five pockets and contrast topstitching"),
    ("jogger", "Joggers", "Drawstring Jogger Pants", "Cotton terry", "Tapered", 600, "Ribbed ankle cuffs"),
    ("track", "Track Pants", "Side Stripe Track Pants", "Polyester knit", "Regular", 520, "Contrast side stripes"),
    ("leggings", "Leggings", "Ankle Length Leggings", "Cotton elastane", "Fitted", 280, "Pull-on stretch waistband"),
    ("palazzo", "Palazzos", "Wide Leg Palazzo Pants", "Viscose", "Wide", 440, "Soft drape and elastic waist"),
    ("shorts", "Shorts", "Weekend Lounge Shorts", "Cotton jersey", "Relaxed", 280, "Drawcord waist"),
    ("bermuda", "Shorts", "Cargo Bermuda Shorts", "Cotton twill", "Regular", 520, "Knee length with flap pockets"),
    ("pyjama", "Nightwear", "Cotton Check Pyjama Pants", "Woven cotton", "Relaxed", 400, "Checked fabric with easy pull-on waist"),
    ("sweat", "Sweatshirts", "Crew Neck Sweatshirt", "Cotton fleece", "Relaxed", 720, "Soft brushed lining and ribbed cuffs"),
    ("cardigan", "Knitwear", "Button Front Cardigan", "Acrylic knit", "Regular", 840, "V-neck with patch pockets"),
]

FURNITURE = [
    ("sofa", "Sofas", "Three Seater Sofa", "Woven upholstery", "198 × 84 × 82", 16800, "Three separate seat cushions"),
    ("loveseat", "Sofas", "Compact Two Seater Sofa", "Cotton blend upholstery", "144 × 78 × 80", 11800, "Padded arms for small living rooms"),
    ("armchair", "Chairs", "Reading Armchair", "Linen blend upholstery", "80 × 78 × 84", 5200, "Deep cushioned seat"),
    ("ottoman", "Stools", "Round Ottoman Footstool", "Velvet upholstery", "48 × 48 × 42", 1480, "Padded circular top"),
    ("chair", "Chairs", "Dining Chair", "Rubberwood", "44 × 48 × 88", 2080, "Open slatted back"),
    ("bench", "Benches", "Entryway Bench", "Solid mango wood", "105 × 36 × 45", 3200, "Lower shelf for footwear"),
    ("stool", "Stools", "Breakfast Bar Stool", "Rubberwood", "36 × 36 × 68", 1280, "Built-in footrest"),
    ("desk", "Desks", "Study Table with Drawer", "Engineered wood", "110 × 55 × 75", 3600, "Single stationery drawer for a home office"),
    ("table", "Dining Tables", "Four Seater Dining Table", "Rubberwood", "120 × 78 × 75", 8400, "Rectangular top, chairs sold separately"),
    ("coffee", "Coffee Tables", "Living Room Coffee Table", "Mango wood", "98 × 55 × 42", 2800, "Open magazine shelf"),
    ("round", "Side Tables", "Round Side Table", "Rubberwood", "46 × 46 × 52", 1200, "Three splayed legs"),
    ("nightstand", "Bedside Tables", "Bedside Table", "Engineered wood", "44 × 38 × 52", 2000, "Single drawer and open cubby"),
    ("shelf", "Bookshelves", "Five Tier Bookshelf", "Engineered wood", "76 × 30 × 180", 4200, "Open bookcase with five compartments"),
    ("cube", "Bookshelves", "Six Cube Storage Shelf", "Engineered wood", "90 × 32 × 64", 2800, "Six equal display cubbies"),
    ("shoe", "Shoe Racks", "Three Tier Shoe Rack", "Pine wood", "80 × 30 × 55", 1200, "Open shelves for quick access"),
    ("wardrobe", "Wardrobes", "Two Door Wardrobe", "Engineered wood", "96 × 52 × 185", 10800, "Full height doors and hanging rail"),
    ("dresser", "Cabinets", "Chest of Four Drawers", "Engineered wood", "80 × 42 × 96", 6400, "Four full-width drawers"),
    ("tv", "TV Units", "Low TV Unit", "Engineered wood", "152 × 40 × 48", 4800, "Centre media shelf and two cabinets"),
    ("single", "Beds", "Single Platform Bed Frame", "Pine wood", "99 × 198 × 82", 7600, "Slatted headboard, mattress sold separately"),
    ("queen", "Beds", "Queen Bed Frame", "Rubberwood", "160 × 208 × 92", 15200, "Panel headboard, mattress sold separately"),
]

DECOR = [
    ("vase", "Vases", "Bottleneck Flower Vase", "Glazed ceramic", "26 cm tall", 480, "Narrow neck for single stems"),
    ("pot", "Planters", "Indoor Plant Pot", "Stoneware", "18 cm diameter", 320, "Matching drainage saucer"),
    ("fluted", "Vases", "Fluted Bud Vase", "Ceramic", "16 cm tall", 280, "Vertical ribbed finish"),
    ("clock", "Wall Clocks", "Round Wall Clock", "Metal and glass", "30 cm diameter", 600, "Minimal hour markers"),
    ("mirror", "Mirrors", "Round Wall Mirror", "Glass and metal", "52 cm diameter", 1480, "Slim coloured frame"),
    ("arch", "Mirrors", "Arched Mirror", "Glass and wood", "45 × 75 cm", 2080, "Rounded arch and flat base"),
    ("print", "Wall Art", "Mountain Landscape Wall Art", "Framed paper print", "40 × 50 cm", 480, "Layered hills and sun print"),
    ("abstract", "Wall Art", "Abstract Arch Wall Art", "Framed paper print", "40 × 50 cm", 480, "Geometric colour blocks"),
    ("frame", "Photo Frames", "Tabletop Photo Frame", "Wood and glass", "10 × 15 cm photo", 200, "Portrait orientation with easel back"),
    ("lamp", "Lighting", "Bedside Table Lamp", "Fabric and ceramic", "38 cm tall", 880, "Tapered shade, bulb sold separately"),
    ("floorlamp", "Lighting", "Tripod Floor Lamp", "Fabric and wood", "148 cm tall", 2400, "Wooden tripod base, bulb sold separately"),
    ("pendant", "Lighting", "Hanging Pendant Lamp", "Powder coated metal", "30 cm diameter", 1000, "Dome shade, bulb sold separately"),
    ("cushion", "Cushions", "Piped Cushion Cover", "Cotton canvas", "45 × 45 cm", 200, "Contrast piping, insert sold separately"),
    ("motif", "Cushions", "Block Print Cushion Cover", "Cotton", "40 × 40 cm", 240, "Floral pattern, insert sold separately"),
    ("rug", "Rugs", "Striped Dhurrie Rug", "Flatwoven cotton", "120 × 180 cm", 1080, "Fringed short edges"),
    ("mat", "Door Mats", "Welcome Door Mat", "Coir", "40 × 65 cm", 240, "Textured surface with border"),
    ("curtain", "Curtains", "Window Curtain Pair", "Cotton blend", "2 panels, 115 × 152 cm each", 760, "Eyelet header for curtain rods"),
    ("basket", "Baskets", "Woven Storage Basket", "Cotton rope", "32 × 28 cm", 520, "Two loop handles"),
    ("candle", "Candles", "Vanilla Jar Candle", "Soy wax and glass", "180 g", 320, "Single cotton wick"),
    ("tray", "Trays", "Decorative Oval Tray", "Resin", "30 × 16 cm", 400, "Raised rim for keys and jewellery"),
]

CLOTH = {"Black": "252832", "Navy Blue": "243f68", "Sage Green": "88a496",
         "Ivory White": "edeade", "Rose Pink": "cc8186", "Maroon": "86344a"}
WOOD = {"Walnut": "734532", "Honey Oak": "c18b52", "Espresso": "463631", "Natural Ash": "d6b78d"}
HOME = {"Terracotta": "bd6549", "Teal": "287274", "Mustard": "d49b39", "Cream": "e4d4b6"}
WAIST = {"chinos", "formal", "cargo", "jeans", "bermuda"}


def listings():
    for rows, prefix, category in [(CLOTHES, "DW", "Fashion & Apparel"),
                                   (FURNITURE, "FU", "Furniture"), (DECOR, "DC", "Home Decor")]:
        for index, (design, shelf, name, material, measure, rupees, detail) in enumerate(rows):
            apparel = rows is CLOTHES
            furniture = rows is FURNITURE
            palette = CLOTH if apparel else WOOD if furniture and index >= 4 else HOME
            brand = ("Gali Basics" if index < 10 else "Nila Loom" if index < 17 else "Metro Cotton") if apparel else (
                "Aangan Living" if furniture else "Kora Home")
            for variant_index, (colour, hex_code) in enumerate(palette.items()):
                number = index * len(palette) + variant_index
                variants = []
                if apparel and design not in {"dupatta", "saree"}:
                    if design in WAIST:
                        variants.append({"name": "Waist", "options": [f"{w}W" for w in range(28, 39, 2)]})
                    else:
                        variants.append({"name": "Size", "options": ["XS", "S", "M", "L", "XL", "XXL"]})
                variants.append({"name": "Finish" if palette is WOOD else "Color", "options": [colour]})
                dimension = measure + " cm (W × D × H)" if furniture else measure
                label = "Fit" if apparel and design not in {"dupatta", "saree"} else "Dimensions"
                yield dict(
                    slug=f"{prefix.lower()}-{design}-{colour.lower().replace(' ', '-')}",
                    sku=f"{prefix}-{design.upper()}-{hex_code.upper()}",
                    title=f"{brand} {name} — {colour}", brand=brand, category=category, subcategory=shelf,
                    description=f"{colour} {name.lower()} in {material.lower()}. {detail}. {label}: {dimension}.",
                    highlights=[detail, material, dimension], specs={"Material": material, label: dimension,
                                "Finish" if palette is WOOD else "Colour": colour},
                    variants=variants, price=rupees / 80, mrp=(rupees + 4 * round(rupees * (0.25 + index % 5 * 0.05) / 4)) / 80,
                    rating=0, stock_qty=4 + number * 13 % (14 if furniture else 70),
                    badge="New arrival" if index % 4 == 0 else None, delivery_days=5 if furniture else 2,
                    return_window_days=10 if furniture else 14, warranty_months=12 if furniture else 0,
                    is_featured=number in (0, 13, 26), is_bestseller=False,
                    image_url=f"/catalog-art/{design}-{hex_code}",
                )
