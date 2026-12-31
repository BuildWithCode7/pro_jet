import uuid
from datetime import datetime, timedelta, timezone
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ecommerce import Order, OrderItem, Product, ProductReview
from app.services.ecommerce_catalog_extra import EXTRA_SEED_PRODUCTS
from app.services.everyday_catalog import listings


SEED_PRODUCTS: list[dict] = [
    {
        "slug": "sonicpulse-anc-headphones",
        "sku": "EL-HD-901",
        "title": "SonicPulse WH-900 Pro Hybrid ANC Wireless Headphones (50Hr Battery, Spatial Audio)",
        "brand": "SonicPulse",
        "category": "Electronics",
        "subcategory": "Headphones",
        "description": "Studio-tuned 40mm beryllium drivers paired with adaptive 45dB Active Noise Cancellation, multipoint Bluetooth 5.3 pairing, memory-foam ear cushions, and USB-C fast charging.",
        "highlights": [
            "Up to 50 hours playback (35 hrs with ANC active) + 10-min rapid charge for 5 hrs",
            "Adaptive 6-mic AI call noise reduction for crystal-clear meetings",
            "Hi-Res LDAC audio with custom EQ in companion app",
            "Foldable travel case and 3.5mm braided aux cable included",
        ],
        "specs": {
            "Connectivity": "Bluetooth 5.3 / USB-C / 3.5mm AUX",
            "Noise Cancellation": "Hybrid Adaptive ANC (up to 45dB)",
            "Battery Life": "50 Hours (ANC Off) / 35 Hours (ANC On)",
            "Weight": "248g",
            "Warranty": "12 Months Manufacturer Warranty",
        },
        "variants": [
            {"name": "Color", "options": ["Obsidian Black", "Titanium Silver", "Deep Navy"]},
        ],
        "price": 45.00,
        "mrp": 56.25,
        "rating": 4.7,
        "stock_qty": 42,
        "badge": "Best Seller",
        "delivery_days": 1,
        "return_window_days": 30,
        "warranty_months": 12,
        "is_featured": True,
        "is_bestseller": True,
    },
    {
        "slug": "lumina-4k-oled-monitor-27",
        "sku": "EL-MN-274",
        "title": "LuminaVision 27-inch 4K UHD OLED USB-C Monitor (144Hz, 99% DCI-P3, HDR600)",
        "brand": "LuminaVision",
        "category": "Electronics",
        "subcategory": "Monitors",
        "description": "Ultra-crisp 3840x2160 144Hz OLED display engineered for creators and programmers with 90W single-cable USB-C power delivery, height-adjustable ergonomic stand, and hardware low-blue-light protection.",
        "highlights": [
            "True 10-bit OLED panel with 0.03ms GTG response time and 1,000,000:1 contrast",
            "Single-cable 90W USB-C power + display + KVM switch for two laptops",
            "Factory calibrated Delta E < 1.5 with 99% DCI-P3 color gamut",
        ],
        "specs": {
            "Screen Size": "27 Inches (3840 x 2160 4K)",
            "Refresh Rate": "144Hz FreeSync Premium Pro",
            "Ports": "2x HDMI 2.1, 1x DisplayPort 1.4, 1x USB-C 90W PD",
            "Warranty": "36 Months On-Site Warranty",
        },
        "variants": [
            {"name": "Size", "options": ["27-inch 4K", "32-inch 4K"]},
        ],
        "price": 498.75,
        "mrp": 623.50,
        "rating": 4.8,
        "stock_qty": 16,
        "badge": "ShopSphere Choice",
        "delivery_days": 2,
        "return_window_days": 30,
        "warranty_months": 36,
        "is_featured": True,
        "is_bestseller": False,
    },
    {
        "slug": "keycraft-mech-pro-tkl",
        "sku": "EL-KB-410",
        "title": "KeyCraft K8 Pro Wireless Mechanical Keyboard (Hot-Swappable, Aluminum Body)",
        "brand": "KeyCraft",
        "category": "Electronics",
        "subcategory": "Keyboards",
        "description": "CNC-machined anodized aluminum 75% mechanical keyboard featuring pre-lubed tactile brown switches, PBT double-shot keycaps, gasket mount dampening, and tri-mode wireless connectivity.",
        "highlights": [
            "Tri-mode connection: 2.4GHz low-latency dongle, Bluetooth 5.1 (3 devices), wired USB-C",
            "QMK / VIA programmable layers for Mac & Windows",
            "Hot-swappable 5-pin PCB — zero soldering needed",
        ],
        "specs": {
            "Layout": "75% Compact (84 Keys)",
            "Battery": "4000 mAh (up to 180 hrs backlit off)",
            "Keycaps": "Cherry Profile Double-Shot PBT",
            "Switches": "Pre-lubed Linear Red / Tactile Brown",
        },
        "variants": [
            {"name": "Switch Type", "options": ["Tactile Brown", "Linear Red", "Silent Ink"]},
        ],
        "price": 35.00,
        "mrp": 43.75,
        "rating": 4.6,
        "stock_qty": 60,
        "badge": "Top Deal",
        "delivery_days": 2,
        "return_window_days": 30,
        "warranty_months": 12,
        "is_featured": False,
        "is_bestseller": True,
    },
    {
        "slug": "aeropod-tws-earbuds-pro",
        "sku": "EL-EB-112",
        "title": "AeroPod Studio True Wireless Earbuds (48dB ANC, IPX5 Waterproof, Qi Charging)",
        "brand": "SonicPulse",
        "category": "Electronics",
        "subcategory": "Earbuds",
        "description": "Featherlight in-ear acoustic earbuds with lossless coaxial dual drivers, 36 hours total case battery, sweat-proof IPX5 sealing, and instant in-ear wear detection.",
        "highlights": [
            "Coaxial 11mm woofer + 6mm planar tweeter",
            "Wireless Qi + USB-C fast charging pocket case",
            "Transparency ambient awareness mode",
        ],
        "specs": {
            "Battery": "9 hrs buds + 27 hrs charging case",
            "Water Resistance": "IPX5",
            "Charging": "USB-C & Qi Wireless",
        },
        "variants": [
            {"name": "Color", "options": ["Pearl White", "Graphite"]},
        ],
        "price": 20.00,
        "mrp": 25.00,
        "rating": 4.5,
        "stock_qty": 95,
        "badge": "Top Deal",
        "delivery_days": 1,
        "return_window_days": 15,
        "warranty_months": 12,
        "is_featured": False,
        "is_bestseller": True,
    },
    {
        "slug": "nova-x15-pro-5g-phone",
        "sku": "MB-PH-515",
        "title": "NovaPhone X15 Pro 5G Unlocked Smartphone (256GB, 120Hz AMOLED, 50MP Periscope)",
        "brand": "NovaTech",
        "category": "Mobiles & Laptops",
        "subcategory": "Smartphones",
        "description": "Flagship titanium-frame 5G smartphone featuring an ultra-bright 2600-nit LTPO AMOLED display, vapor-chamber cooling, triple 50MP OIS pro camera array, and 80W turbo charging.",
        "highlights": [
            "6.7-inch LTPO 1-120Hz AMOLED Gorilla Glass Victus 2 display",
            "Triple 50MP camera system with 5x optical telephoto zoom & 4K60 Dolby Vision",
            "5000mAh all-day battery — 0 to 100% in 34 minutes",
        ],
        "specs": {
            "Storage / RAM": "256GB UFS 4.0 / 12GB LPDDR5X",
            "Display": "6.7-inch QHD+ 120Hz LTPO AMOLED",
            "Battery": "5000 mAh (80W Wired + 30W Wireless)",
            "Protection": "IP68 Dust & Water Resistant",
        },
        "variants": [
            {"name": "Storage", "options": ["256GB", "512GB"]},
            {"name": "Color", "options": ["Titanium Natural", "Desert Gold", "Space Black"]},
        ],
        "price": 411.25,
        "mrp": 514.00,
        "rating": 4.8,
        "stock_qty": 28,
        "badge": "ShopSphere Choice",
        "delivery_days": 1,
        "return_window_days": 15,
        "warranty_months": 12,
        "is_featured": True,
        "is_bestseller": True,
    },
    {
        "slug": "zenbook-air-14-laptop",
        "sku": "MB-LP-140",
        "title": "ApexBook Air 14 Ultra-Slim AI Laptop (16GB RAM, 512GB NVMe, 18Hr Battery)",
        "brand": "NovaTech",
        "category": "Mobiles & Laptops",
        "subcategory": "Laptops",
        "description": "Weighing only 1.15 kg in a milled magnesium chassis, the ApexBook Air 14 delivers silent fanless efficiency, a crisp 2.8K anti-glare display, Wi-Fi 7, and two Thunderbolt 4 ports.",
        "highlights": [
            "14-inch 2.8K IPS 120Hz display with 100% sRGB accuracy",
            "16GB high-bandwidth unified RAM + 512GB PCIe 4.0 SSD",
            "Full-day 18-hour battery with compact 65W GaN charger",
        ],
        "specs": {
            "Memory": "16GB LPDDR5X",
            "Storage": "512GB Gen4 NVMe SSD",
            "Weight": "1.15 kg",
            "Ports": "2x USB4/Thunderbolt, HDMI 2.1, MagCharge, 3.5mm",
        },
        "variants": [
            {"name": "Memory", "options": ["16GB / 512GB", "32GB / 1TB"]},
            {"name": "Finish", "options": ["Starlight Silver", "Midnight Slate"]},
        ],
        "price": 686.25,
        "mrp": 857.75,
        "rating": 4.9,
        "stock_qty": 14,
        "badge": "Best Seller",
        "delivery_days": 2,
        "return_window_days": 15,
        "warranty_months": 24,
        "is_featured": True,
        "is_bestseller": True,
    },
    {
        "slug": "pulsewatch-gt-amoled",
        "sku": "MB-SW-209",
        "title": "PulseWatch GT4 Dual-GPS Smartwatch (AMOLED, 14-Day Battery, ECG & SpO2)",
        "brand": "SonicPulse",
        "category": "Mobiles & Laptops",
        "subcategory": "Wearables",
        "description": "Sapphire-crystal stainless steel smartwatch offering dual-band L1+L5 GNSS route mapping, continuous heart-rate variability, sleep staging, Bluetooth calling, and 5ATM swim waterproofing.",
        "highlights": [
            "Always-on 1.43-inch AMOLED display protected by sapphire glass",
            "Up to 14 days typical battery life on single magnetic charge",
            "100+ workout modes with automatic lap detection",
        ],
        "specs": {
            "Water Rating": "5ATM + IP68",
            "Battery": "Up to 14 Days",
            "Compatibility": "iOS & Android",
        },
        "variants": [
            {"name": "Strap", "options": ["Fluoroelastomer Sport", "Woven Nylon", "Brown Leather"]},
        ],
        "price": 30.00,
        "mrp": 37.50,
        "rating": 4.6,
        "stock_qty": 52,
        "badge": "Trending",
        "delivery_days": 1,
        "return_window_days": 30,
        "warranty_months": 12,
        "is_featured": False,
        "is_bestseller": False,
    },
    {
        "slug": "urbanweave-cotton-hoodie",
        "sku": "FA-HD-302",
        "title": "UrbanWeave 420GSM Heavyweight Organic Cotton Pullover Hoodie",
        "brand": "UrbanWeave",
        "category": "Fashion & Apparel",
        "subcategory": "Hoodies & Sweatshirts",
        "description": "Pre-shrunk combed organic ring-spun cotton fleece featuring dropped shoulders, double-lined structured hood, ribbed cuffs that hold shape wash after wash, and deep kangaroo pocket.",
        "highlights": [
            "100% GOTS-certified 420GSM French Terry cotton",
            "Pre-washed for zero shrinkage and soft lived-in drape",
            "Reinforced double-needle seams",
        ],
        "specs": {
            "Fabric": "100% Organic Cotton Fleece (420 GSM)",
            "Fit": "Relaxed Boxy Fit",
            "Care": "Machine Wash Cold, Tumble Dry Low",
        },
        "variants": [
            {"name": "Size", "options": ["S", "M", "L", "XL", "XXL"]},
            {"name": "Color", "options": ["Heather Charcoal", "Forest Olive", "Sandstone", "Jet Black"]},
        ],
        "price": 12.50,
        "mrp": 15.50,
        "rating": 4.7,
        "stock_qty": 120,
        "badge": "Best Seller",
        "delivery_days": 2,
        "return_window_days": 30,
        "warranty_months": 0,
        "is_featured": True,
        "is_bestseller": True,
    },
    {
        "slug": "striderun-cloudfoam-sneakers",
        "sku": "FA-SH-708",
        "title": "StrideRun AeroGlide Men's & Women's Knit Running Sneakers",
        "brand": "StrideRun",
        "category": "Fashion & Apparel",
        "subcategory": "Footwear",
        "description": "Engineered breathable fly-knit upper over dual-density nitrogen-infused midsole foam and high-abrasion carbon rubber outsole built for daily road miles or all-day city walking.",
        "highlights": [
            "Featherweight 245g design with 8mm heel-to-toe drop",
            "Seamless knit collar eliminates heel blisters",
            "High-traction wet/dry rubber waffle outsole",
        ],
        "specs": {
            "Upper": "Breathable 3D Engineered Knit",
            "Midsole": "Dual-Density Nitrogen Foam",
            "Weight": "245g (US 9)",
        },
        "variants": [
            {"name": "Size", "options": ["US 7", "US 8", "US 9", "US 10", "US 11"]},
            {"name": "Color", "options": ["Cloud White / Cobalt", "Carbon Black", "Volt Coral"]},
        ],
        "price": 20.00,
        "mrp": 25.00,
        "rating": 4.5,
        "stock_qty": 75,
        "badge": "Top Deal",
        "delivery_days": 2,
        "return_window_days": 30,
        "warranty_months": 6,
        "is_featured": False,
        "is_bestseller": True,
    },
    {
        "slug": "nomadpack-commuter-backpack",
        "sku": "FA-BG-118",
        "title": "NomadPack Weatherproof 28L Laptop & Travel Backpack (Fits 16-inch MacBook)",
        "brand": "NomadPack",
        "category": "Fashion & Apparel",
        "subcategory": "Bags & Luggage",
        "description": "Ballistic 1680D water-repellent cordura commuter backpack featuring YKK AquaGuard zippers, suspended fleece 16-inch laptop vault, hidden RFID passport pocket, and luggage pass-through strap.",
        "highlights": [
            "28L clamshell main compartment opens flat for weekend travel",
            "Padded suspended laptop compartment fits up to 16.2-inch laptops",
            "Ergonomic ventilated back panel and magnetic sternum buckle",
        ],
        "specs": {
            "Capacity": "28 Liters",
            "Material": "1680D Ballistic Nylon + YKK AquaGuard",
            "Weight": "1.05 kg",
        },
        "variants": [
            {"name": "Color", "options": ["Matte Black", "Slate Olive"]},
        ],
        "price": 15.00,
        "mrp": 18.75,
        "rating": 4.8,
        "stock_qty": 39,
        "badge": "ShopSphere Choice",
        "delivery_days": 2,
        "return_window_days": 30,
        "warranty_months": 24,
        "is_featured": False,
        "is_bestseller": False,
    },
    {
        "slug": "baristapro-espresso-maker",
        "sku": "HK-CF-605",
        "title": "BaristaCraft 20-Bar Stainless Steel Espresso & Cappuccino Maker with Milk Frother",
        "brand": "BaristaCraft",
        "category": "Home & Kitchen",
        "subcategory": "Coffee & Appliances",
        "description": "Italian 20-bar ULKA pressure pump with PID thermoblock precise temperature stability, 58mm commercial stainless portafilter, and articulating micro-foam steam wand for cafe-grade lattes at home.",
        "highlights": [
            "Heats up in 35 seconds with PID +/-1C brew stability",
            "Pre-infusion bloom cycle extracts rich golden crema",
            "Removable 1.8L BPA-free water tank & heated cup warmer top",
        ],
        "specs": {
            "Pump Pressure": "20-Bar Italian Pump",
            "Water Tank": "1.8 Liters Removable",
            "Power": "1450W PID Thermoblock",
            "Body": "Brushed 304 Stainless Steel",
        },
        "variants": [
            {"name": "Edition", "options": ["Brushed Steel", "Matte Espresso Black"]},
        ],
        "price": 110.00,
        "mrp": 137.50,
        "rating": 4.7,
        "stock_qty": 9,
        "badge": "Best Seller",
        "delivery_days": 3,
        "return_window_days": 30,
        "warranty_months": 24,
        "is_featured": True,
        "is_bestseller": True,
    },
    {
        "slug": "pureair-h13-smart-purifier",
        "sku": "HK-AP-330",
        "title": "PureAir Sense Smart H13 True HEPA Air Purifier (Covers 950 sq.ft, Whisper Quiet 21dB)",
        "brand": "PureAir",
        "category": "Home & Kitchen",
        "subcategory": "Air Quality",
        "description": "Medical-grade 3-stage 360-degree filtration (Pre-filter, H13 True HEPA capturing 99.97% of 0.3-micron allergens/dust, and activated carbon pellet filter) with live laser PM2.5 auto-adjust sensor.",
        "highlights": [
            "Purifies 950 sq.ft living spaces 2x per hour (CADR 320 CFM)",
            "Real-time PM2.5 air-quality ring & whisper-quiet 21dB Sleep Mode",
            "App & voice schedule control with zero-ozone certification",
        ],
        "specs": {
            "Coverage": "Up to 950 sq. ft.",
            "Filter Type": "3-Stage H13 True HEPA + Carbon",
            "Noise Level": "21dB (Sleep) - 48dB (Turbo)",
        },
        "variants": [
            {"name": "Color", "options": ["Arctic White", "Warm Grey"]},
        ],
        "price": 97.50,
        "mrp": 122.00,
        "rating": 4.6,
        "stock_qty": 34,
        "badge": "Top Deal",
        "delivery_days": 2,
        "return_window_days": 30,
        "warranty_months": 24,
        "is_featured": False,
        "is_bestseller": False,
    },
    # --- Health & Medical Devices ---
    {
        "slug": "medcare-bp-monitor-pro",
        "sku": "HL-BP-101",
        "title": "MedCare AutoPro Digital Upper-Arm Blood Pressure Monitor (Large Backlit LCD, Wide Cuff)",
        "brand": "MedCare",
        "category": "Health & Medical",
        "subcategory": "Medical Diagnostics",
        "description": "Clinically validated oscillometric upper-arm blood pressure monitor featuring one-touch cuff inflation, 2-user x 120-reading memory bank, irregular heartbeat indicator, and wide-range cuff (22–42 cm).",
        "highlights": [
            "Clinically accurate systolic/diastolic BP & pulse rate readout in 35 seconds",
            "Automatic irregular heartbeat & morning hypertension alert indicator",
            "Includes wide 22-42 cm D-ring arm cuff, USB-C cable, 4x AA batteries & pouch",
        ],
        "specs": {
            "Measurement Method": "Oscillometric Automatic Upper Arm",
            "Cuff Circumference": "22 cm - 42 cm Universal Fit",
            "Memory Storage": "240 Readings (2 Users x 120)",
            "Power Source": "USB-C Cable or 4x AA Batteries",
            "Certification": "FDA 510(k) / CE Clinical Grade",
        },
        "variants": [
            {"name": "Cuff Kit", "options": ["Standard + Wide Cuff (22-42cm)", "Monitor + AC Adapter"]},
        ],
        "price": 18.00,
        "mrp": 22.50,
        "rating": 4.8,
        "stock_qty": 38,
        "badge": "ShopSphere Choice",
        "delivery_days": 1,
        "return_window_days": 30,
        "warranty_months": 24,
        "is_featured": True,
        "is_bestseller": True,
    },
    {
        "slug": "thermoscan-infrared-thermometer",
        "sku": "HL-TH-202",
        "title": "ThermoScan Clinical Non-Contact Infrared Forehead & Object Thermometer",
        "brand": "MedCare",
        "category": "Health & Medical",
        "subcategory": "Thermometers",
        "description": "Fast 1-second hygienic non-contact infrared sensor safe for infants, adults, and room/milk surface checks with color-coded tri-zone fever warning backlight and silent night mode.",
        "highlights": [
            "1-second rapid reading from 3 cm non-contact distance (+/-0.2C accuracy)",
            "Tri-color fever backlight (Green normal, Amber elevated, Red high fever)",
            "Stores last 32 temperature measurements with C / F toggle",
        ],
        "specs": {
            "Reading Time": "1 Second",
            "Measuring Range": "32.0C - 42.9C (Body) / 0C - 100C (Surface)",
            "Display": "Backlit Night-View LED",
            "Battery": "2x AAA Included",
        },
        "variants": [
            {"name": "Pack", "options": ["Single Unit + Case", "Family Dual Pack"]},
        ],
        "price": 10.00,
        "mrp": 12.50,
        "rating": 4.7,
        "stock_qty": 54,
        "badge": "Best Seller",
        "delivery_days": 1,
        "return_window_days": 30,
        "warranty_months": 12,
        "is_featured": False,
        "is_bestseller": True,
    },
    {
        "slug": "oxipulse-fingertip-oximeter",
        "sku": "HL-OX-303",
        "title": "OxiPulse Pro OLED Fingertip Pulse Oximeter (SpO2 Blood Oxygen & Heart Rate)",
        "brand": "OxiPulse",
        "category": "Health & Medical",
        "subcategory": "Respiratory Care",
        "description": "Portable dual-wavelength LED/OLED blood oxygen saturation and pulse monitor with plethysmograph waveform, perfusion index display, and rotatable multi-directional readout for athletes and home care.",
        "highlights": [
            "Reads SpO2 (70%-100%), pulse rate (30-250 BPM) & perfusion index in 6 seconds",
            "High-contrast dual-color rotating OLED screen visible in dark or sunlight",
            "Hypoallergenic medical silicone finger chamber fits adults & kids 8+",
        ],
        "specs": {
            "SpO2 Accuracy": "+/-2% (70%-100% range)",
            "Display Type": "4-Direction Color OLED + Waveform",
            "Auto Power-Off": "8 Seconds After Finger Removal",
        },
        "variants": [
            {"name": "Finish", "options": ["Arctic White & Slate", "Midnight Black"]},
        ],
        "price": 8.00,
        "mrp": 10.00,
        "rating": 4.6,
        "stock_qty": 45,
        "badge": None,
        "delivery_days": 1,
        "return_window_days": 30,
        "warranty_months": 12,
        "is_featured": False,
        "is_bestseller": False,
    },
    {
        "slug": "safeguard-emergency-first-aid-kit",
        "sku": "HL-FA-404",
        "title": "SafeGuard 120-Piece Waterproof Hard-Shell Medical & Trauma First Aid Kit",
        "brand": "SafeGuard",
        "category": "Health & Medical",
        "subcategory": "First Aid",
        "description": "OSHA-compliant EVA water-resistant travel and home first aid case neatly partitioned with sterile gauze, antiseptic wipes, trauma shears, instant cold pack, butterfly closures, and blister dressings.",
        "highlights": [
            "120 hospital-grade sterile bandages, burn gel, shears, tweezers & tourniquet",
            "Crush-resistant waterproof EVA zipper case weighs only 480g",
            "Labeled mesh pockets for rapid emergency access in car, gym, or hiking",
        ],
        "specs": {
            "Piece Count": "120 Sterile Medical Supplies",
            "Case Material": "Waterproof EVA Hard Shell",
            "Dimensions": "22 cm x 16 cm x 8 cm",
        },
        "variants": [
            {"name": "Kit Edition", "options": ["120-Pc Home & Car", "240-Pc Family & Outdoor"]},
        ],
        "price": 7.50,
        "mrp": 9.50,
        "rating": 4.9,
        "stock_qty": 27,
        "badge": "ShopSphere Choice",
        "delivery_days": 2,
        "return_window_days": 30,
        "warranty_months": 0,
        "is_featured": True,
        "is_bestseller": True,
    },
    # --- Workout Supplements & Sports Nutrition ---
    {
        "slug": "purewhey-isolate-chocolate-2kg",
        "sku": "SP-WP-501",
        "title": "PureWhey Gold 100% Grass-Fed Whey Protein Isolate Powder (2kg Tub, 27g Protein/Scoop)",
        "brand": "PureWhey",
        "category": "Workout Supplements",
        "subcategory": "Protein Powder",
        "description": "Cold-filtered micro-fraction whey protein isolate delivering 27g fast-absorbing complete protein, 6.2g natural BCAAs, and under 1g carbs & sugar per serving with zero artificial fillers or amino spiking.",
        "highlights": [
            "27g ultra-clean whey isolate + 5g+ glutamine precursors per 30g scoop",
            "Digestive enzyme blend (Lactase + Bromelain) for zero bloating",
            "Informed-Sport batch-tested free of banned substances",
        ],
        "specs": {
            "Net Weight": "2 kg (66 Servings)",
            "Protein Per Serving": "27g Protein / 118 kcal / <1g Sugar",
            "Diet Type": "Vegetarian, Soy-Free, Gluten-Free",
            "Shelf Life": "18 Months Sealed",
        },
        "variants": [
            {"name": "Flavor", "options": ["Double Rich Chocolate", "Vanilla Bean", "Café Mocha"]},
            {"name": "Size", "options": ["2 kg (66 Servings)", "1 kg (33 Servings)"]},
        ],
        "price": 60.00,
        "mrp": 75.00,
        "rating": 4.8,
        "stock_qty": 11,
        "badge": "Best Seller",
        "delivery_days": 1,
        "return_window_days": 15,
        "warranty_months": 0,
        "is_featured": True,
        "is_bestseller": True,
    },
    {
        "slug": "creapure-creatine-monohydrate",
        "sku": "SP-CR-502",
        "title": "MuscleLab 100% Pure Micronized Creatine Monohydrate (500g / 100 Servings, Unflavored)",
        "brand": "MuscleLab",
        "category": "Workout Supplements",
        "subcategory": "Creatine",
        "description": "200-mesh pharmaceutical-grade micronized creatine monohydrate engineered for rapid water solubility and ATP cellular strength regeneration during explosive hypertrophy and sprint sets.",
        "highlights": [
            "5g pure micronized creatine monohydrate per calibrated scoop — zero fillers",
            "Dissolves smoothly in water, juice, or whey shakes without gritty residue",
            "Supports lean strength output, power recovery & muscle hydration",
        ],
        "specs": {
            "Net Weight": "500g (100 Servings)",
            "Mesh Grade": "200-Mesh Ultra Micronized",
            "Purity": "99.9% HPLC Verified Monohydrate",
            "Flavor": "Unflavored (Mixes Anywhere)",
        },
        "variants": [
            {"name": "Pack Size", "options": ["500g (100 Servings)", "250g (50 Servings)"]},
        ],
        "price": 20.00,
        "mrp": 25.00,
        "rating": 4.9,
        "stock_qty": 66,
        "badge": "ShopSphere Choice",
        "delivery_days": 1,
        "return_window_days": 15,
        "warranty_months": 0,
        "is_featured": True,
        "is_bestseller": True,
    },
    {
        "slug": "nitroboost-preworkout-berry",
        "sku": "SP-PW-503",
        "title": "NitroBoost Clinical Pre-Workout Energy + Stainless Steel Gym Shaker Combo (30 Servings)",
        "brand": "MuscleLab",
        "category": "Workout Supplements",
        "subcategory": "Pre-Workout",
        "description": "Full-disclosure pre-training formula uniting 6000mg L-Citrulline Malate, 3200mg Beta-Alanine, and 200mg smooth natural caffeine + L-Theanine bundled with a double-wall 700ml steel shaker bottle.",
        "highlights": [
            "6g L-Citrulline pump matrix + 3.2g endurance Beta-Alanine (no proprietary blends)",
            "Clean energy focus without post-workout crash",
            "Includes leakproof 700ml stainless steel shaker with wire whisk ball",
        ],
        "specs": {
            "Servings": "30 Servings + 700ml Shaker",
            "Caffeine": "200mg Natural Green Tea + L-Theanine",
            "Sugar": "0g Zero Sugar",
        },
        "variants": [
            {"name": "Flavor", "options": ["Wild Berry Punch", "Blue Raspberry", "Watermelon Ice"]},
        ],
        "price": 18.00,
        "mrp": 22.50,
        "rating": 4.7,
        "stock_qty": 29,
        "badge": "Top Deal",
        "delivery_days": 2,
        "return_window_days": 15,
        "warranty_months": 0,
        "is_featured": False,
        "is_bestseller": True,
    },
    {
        "slug": "vitalcore-omega3-multivitamin-pack",
        "sku": "SP-MV-504",
        "title": "VitalCore Triple-Strength Omega-3 Fish Oil + Men's/Women's Daily Multivitamin Pack",
        "brand": "VitalCore",
        "category": "Workout Supplements",
        "subcategory": "Vitamins & Recovery",
        "description": "Complete joint, heart, and immune recovery duo combining molecularly distilled enteric-coated Omega-3 (900mg EPA/DHA) softgels with a 24-vitamin/mineral methylated active lifestyle multivitamin.",
        "highlights": [
            "Enteric-coated lemon-infused Omega-3 softgels — zero fishy aftertaste",
            "Methylated B-Complex, Vitamin D3+K2, Magnesium & Zinc Chelate",
            "60-day wellness combo supply (120 Omega-3 softgels + 60 multis)",
        ],
        "specs": {
            "Supply": "60-Day Value Stack",
            "EPA / DHA Per Serving": "540mg EPA / 360mg DHA",
            "Testing": "Heavy-Metal & Mercury Purified",
        },
        "variants": [
            {"name": "Formula", "options": ["Active Stack (Men & Women)", "Sport High-Potency"]},
        ],
        "price": 12.50,
        "mrp": 15.50,
        "rating": 4.8,
        "stock_qty": 82,
        "badge": "Trending",
        "delivery_days": 1,
        "return_window_days": 15,
        "warranty_months": 0,
        "is_featured": False,
        "is_bestseller": False,
    },
    # --- Expanded Clothing & Apparel ---
    {
        "slug": "threadcraft-oxford-button-shirt",
        "sku": "FA-SH-310",
        "title": "ThreadCraft Tailored 100% Combed Cotton Oxford Button-Down Long Sleeve Shirt",
        "brand": "ThreadCraft",
        "category": "Fashion & Apparel",
        "subcategory": "Shirts",
        "description": "Timeless textured basketweave cotton Oxford shirt cut with a versatile modern regular-tailored silhouette, reinforced lock-stitch buttons, back box pleat, and wrinkle-smoothing enzyme wash.",
        "highlights": [
            "100% long-staple breathable brushed Oxford cotton",
            "Button-down collar works cleanly untucked or under blazers",
            "Pre-washed for soft feel from day one with minimal ironing",
        ],
        "specs": {
            "Fabric": "100% Combed Oxford Cotton",
            "Fit": "Modern Regular Fit",
            "Sleeve": "Long Sleeve Barrel Cuff",
        },
        "variants": [
            {"name": "Size", "options": ["S", "M", "L", "XL", "XXL"]},
            {"name": "Color", "options": ["Sky Blue", "Crisp White", "Soft Sage"]},
        ],
        "price": 10.00,
        "mrp": 12.50,
        "rating": 4.7,
        "stock_qty": 90,
        "badge": "Best Seller",
        "delivery_days": 2,
        "return_window_days": 30,
        "warranty_months": 0,
        "is_featured": True,
        "is_bestseller": True,
    },
    {
        "slug": "denimforge-slim-stretch-jeans",
        "sku": "FA-JN-312",
        "title": "DenimForge Comfort-Flex Indigo Selvedge Slim-Fit Stretch Denim Jeans",
        "brand": "DenimForge",
        "category": "Fashion & Apparel",
        "subcategory": "Jeans & Bottoms",
        "description": "12.5oz ringspun cotton twill woven with 2% recovery elastane so jeans stay sharp all day without knee bagging, finished with antique copper rivets and five utility pockets.",
        "highlights": [
            "98% organic indigo cotton + 2% flex stretch elastane",
            "Mid-rise slim tapered leg silhouette fits boots or sneakers",
            "Reinforced YKK brass fly zipper and double-bar-tack belt loops",
        ],
        "specs": {
            "Fabric": "12.5oz Cotton Stretch Denim (98/2)",
            "Rise / Fit": "Mid-Rise Slim Tapered",
            "Wash": "Deep Raw Indigo Wash",
        },
        "variants": [
            {"name": "Waist", "options": ["30W", "32W", "34W", "36W", "38W"]},
            {"name": "Wash", "options": ["Deep Indigo", "Charcoal Rinse", "Vintage Mid Blue"]},
        ],
        "price": 16.00,
        "mrp": 20.00,
        "rating": 4.6,
        "stock_qty": 64,
        "badge": "Top Deal",
        "delivery_days": 2,
        "return_window_days": 30,
        "warranty_months": 0,
        "is_featured": False,
        "is_bestseller": True,
    },
    {
        "slug": "aerodry-athletic-training-tee",
        "sku": "FA-TS-314",
        "title": "AeroDry Moisture-Wicking Breathable Mesh Performance Gym & Running T-Shirt",
        "brand": "StrideRun",
        "category": "Fashion & Apparel",
        "subcategory": "Activewear",
        "description": "Featherweight micro-perforated polyester-spandex training shirt engineered to pull sweat away cleanly, featuring underarm gusset ventilation, anti-odor silver finish, and chafe-free flatlock seams.",
        "highlights": [
            "Rapid sweat-wicking 4-way stretch technical mesh fabric",
            "Flatlock anti-chafe seams and reflective back trim",
            "Anti-odor treatment stays fresh across heavy gym & cardio sessions",
        ],
        "specs": {
            "Material": "90% Recycled Micro-Poly / 10% Spandex",
            "Weight": "145 GSM Lightweight",
            "Fit": "Athletic Sculpted Fit",
        },
        "variants": [
            {"name": "Size", "options": ["S", "M", "L", "XL", "XXL"]},
            {"name": "Color", "options": ["Deep Navy", "Stealth Black", "Slate Heather"]},
        ],
        "price": 5.00,
        "mrp": 6.25,
        "rating": 4.8,
        "stock_qty": 110,
        "badge": "Best Seller",
        "delivery_days": 1,
        "return_window_days": 30,
        "warranty_months": 0,
        "is_featured": False,
        "is_bestseller": True,
    },
    {
        "slug": "alpineguard-lightweight-puffer-jacket",
        "sku": "FA-JK-316",
        "title": "AlpineGuard Quilted Water-Resistant Insulated Packable Hooded Puffer Jacket",
        "brand": "UrbanWeave",
        "category": "Fashion & Apparel",
        "subcategory": "Outerwear & Jackets",
        "description": "All-weather quilted ripstop nylon jacket filled with ultra-warm vegan down-alternative insulation, featuring DWR rain-repellent coating, fleece-lined zip hand pockets, and an adjustable storm hood.",
        "highlights": [
            "Windproof & DWR water-resistant micro-ripstop matte shell",
            "Compresses neatly into included travel stuff sack (420g)",
            "Two zippered outer handwarmer pockets + two deep interior stash pockets",
        ],
        "specs": {
            "Shell": "100% Ripstop Nylon with DWR Finish",
            "Insulation": "Recycled Thermal Lofty Fill (-10C Rated)",
            "Closure": "Heavy-Duty Two-Way Storm Zip",
        },
        "variants": [
            {"name": "Size", "options": ["S", "M", "L", "XL", "XXL"]},
            {"name": "Color", "options": ["Matte Charcoal Black", "Alpine Olive", "Deep Navy"]},
        ],
        "price": 27.50,
        "mrp": 34.50,
        "rating": 4.8,
        "stock_qty": 14,
        "badge": "ShopSphere Choice",
        "delivery_days": 2,
        "return_window_days": 30,
        "warranty_months": 12,
        "is_featured": True,
        "is_bestseller": True,
    },
]

SEED_PRODUCTS.extend(EXTRA_SEED_PRODUCTS)
SEED_PRODUCTS.extend(listings())


async def ensure_store_seeded(db: AsyncSession, organization_id: uuid.UUID) -> None:
    """Idempotently populate and reconcile the full multi-category catalog and sample orders."""
    from app.config import get_settings
    if not get_settings().demo:
        return
    seeded_slugs = {p["slug"] for p in SEED_PRODUCTS}
    # Avoid hydrating hundreds of product records on every chat and store request.
    existing_slugs = set((await db.scalars(select(Product.slug).where(
        Product.organization_id == organization_id))).all())
    if seeded_slugs.issubset(existing_slugs):
        return
    existing_prods = list(
        (await db.execute(select(Product).where(Product.organization_id == organization_id))).scalars().all()
    )
    existing_by_slug = {prod.slug: prod for prod in existing_prods}

    changed = False
    for prod in existing_prods:
        if prod.slug in seeded_slugs and prod.image_url.endswith(".svg"):
            new_url = f"/products/{prod.slug}.jpg"
            prod.image_url = new_url
            prod.gallery_urls = [new_url]
            changed = True

    if existing_prods:
        existing_items = list(
            (
                await db.execute(
                    select(OrderItem)
                    .join(Order, Order.id == OrderItem.order_id)
                    .where(Order.organization_id == organization_id)
                )
            )
            .scalars()
            .all()
        )
        for item in existing_items:
            if item.product_slug in seeded_slugs and item.image_url.endswith(".svg"):
                item.image_url = f"/products/{item.product_slug}.jpg"
                changed = True

    # Upsert any newly added SEED_PRODUCTS not yet present in DB (preserves existing orders & edits)
    products_by_slug: dict[str, Product] = dict(existing_by_slug)
    inserted_any = False
    for idx, p in enumerate(SEED_PRODUCTS):
        if p["slug"] in existing_by_slug:
            continue
        discount = max(0, int(round((1 - (p["price"] / p["mrp"])) * 100)))
        img = p.get("image_url") or f"/products/{p['slug']}.jpg"
        prod = Product(
            id=uuid.uuid4(),
            organization_id=organization_id,
            slug=p["slug"],
            sku=p["sku"],
            title=p["title"],
            brand=p["brand"],
            category=p["category"],
            subcategory=p["subcategory"],
            description=p["description"],
            highlights=p["highlights"],
            specs=p["specs"],
            variants=p["variants"],
            price=p["price"],
            mrp=p["mrp"],
            discount_percent=discount,
            rating=p["rating"],
            review_count=128 + idx * 37 if p["rating"] else 0,
            stock_qty=p["stock_qty"],
            image_url=img,
            gallery_urls=[img],
            seller_name="ShopSphere Retail Assured",
            badge=p["badge"],
            delivery_days=p["delivery_days"],
            free_delivery=True,
            cash_on_delivery=True,
            return_window_days=p["return_window_days"],
            warranty_months=p["warranty_months"],
            is_featured=p["is_featured"],
            is_bestseller=p["is_bestseller"],
        )
        db.add(prod)
        products_by_slug[p["slug"]] = prod
        inserted_any = True
        changed = True

        if not p["rating"]:
            continue
        db.add(
            ProductReview(
                organization_id=organization_id,
                product_id=prod.id,
                reviewer_name="Alex Rivera",
                rating=5,
                title="Exceeded expectations — fast delivery & build quality",
                comment=f"Ordered the {p['brand']} {p['subcategory'].lower()} and it arrived a day ahead of schedule. Packaging was sealed cleanly and quality feels genuinely premium.",
                verified_purchase=True,
                helpful_count=19 + idx,
            )
        )
        db.add(
            ProductReview(
                organization_id=organization_id,
                product_id=prod.id,
                reviewer_name="Priya Nair",
                rating=4 if idx % 3 == 0 else 5,
                title="Great value during the sale",
                comment="Does everything advertised right out of the box. Would definitely recommend to anyone comparing brands in this price tier.",
                verified_purchase=True,
                helpful_count=8 + idx,
            )
        )

    if existing_prods:
        if changed:
            await db.commit()
        return

    await db.flush()

    now = datetime.now(timezone.utc)
    default_addr = {
        "full_name": "Sarah Jenkins",
        "phone": "+1-555-0192",
        "line1": "742 Evergreen Terrace, Apt 4B",
        "line2": "Near Central Hub",
        "city": "Austin",
        "state": "TX",
        "postal_code": "78701",
        "country": "United States",
    }

    # Pre-seeded realistic customer orders covering all lifecycle states
    sample_orders = [
        {
            "order_number": "ORD-2026-1001",
            "status": "out_for_delivery",
            "payment_method": "card",
            "payment_status": "paid",
            "carrier": "ShopSphere Express",
            "tracking_number": "TRK-SS-9948201",
            "eta_days": 0,
            "created_ago_days": 2,
            "items": [
                ("sonicpulse-anc-headphones", 1, "Obsidian Black"),
            ],
            "events": [
                {"status": "placed", "title": "Order Placed", "location": "Austin, TX", "detail": "Order confirmed via card checkout", "offset_hours": -48},
                {"status": "packed", "title": "Packed at Fulfillment Center", "location": "Dallas FC Hub", "detail": "Item quality-checked & sealed", "offset_hours": -36},
                {"status": "shipped", "title": "Shipped via ShopSphere Express", "location": "Round Rock Sort Facility", "detail": "Package departed regional sorting facility", "offset_hours": -18},
                {"status": "out_for_delivery", "title": "Out for Delivery", "location": "Austin Local Hub", "detail": "Delivery associate is on route (Arriving Today by 8:00 PM)", "offset_hours": -3},
            ],
        },
        {
            "order_number": "ORD-2026-1002",
            "status": "delivered",
            "payment_method": "upi",
            "payment_status": "paid",
            "carrier": "BlueDart Air",
            "tracking_number": "TRK-BD-4410892",
            "eta_days": -4,
            "created_ago_days": 8,
            "items": [
                ("urbanweave-cotton-hoodie", 1, "L / Forest Olive"),
                ("striderun-cloudfoam-sneakers", 1, "US 9 / Cloud White / Cobalt"),
            ],
            "events": [
                {"status": "placed", "title": "Order Placed", "location": "Austin, TX", "detail": "Instant UPI payment verified", "offset_hours": -192},
                {"status": "packed", "title": "Packed", "location": "Phoenix Apparel Hub", "detail": "Dispatched from warehouse", "offset_hours": -170},
                {"status": "shipped", "title": "In Transit", "location": "El Paso Transit", "detail": "Arrived at destination city hub", "offset_hours": -120},
                {"status": "delivered", "title": "Delivered", "location": "Austin, TX (Front Door)", "detail": "Signed & delivered safely — eligible for 30-day return/exchange", "offset_hours": -96},
            ],
        },
        {
            "order_number": "ORD-2026-1003",
            "status": "shipped",
            "payment_method": "card",
            "payment_status": "paid",
            "carrier": "ShopSphere Express",
            "tracking_number": "TRK-SS-7731205",
            "eta_days": 2,
            "created_ago_days": 1,
            "items": [
                ("baristapro-espresso-maker", 1, "Brushed Steel"),
            ],
            "events": [
                {"status": "placed", "title": "Order Placed", "location": "Austin, TX", "detail": "Order payment authorized", "offset_hours": -28},
                {"status": "confirmed", "title": "Seller Confirmed", "location": "Chicago Warehouse", "detail": "Inventory reserved for dispatch", "offset_hours": -22},
                {"status": "packed", "title": "Packed", "location": "Chicago Warehouse", "detail": "Protective fragile packaging applied", "offset_hours": -14},
                {"status": "shipped", "title": "Shipped", "location": "Memphis Air Hub", "detail": "In transit to Austin destination center", "offset_hours": -6},
            ],
        },
        {
            "order_number": "ORD-2026-1004",
            "status": "confirmed",
            "payment_method": "cod",
            "payment_status": "pending_cod",
            "carrier": "ShopSphere Express",
            "tracking_number": "TRK-SS-5519034",
            "eta_days": 2,
            "created_ago_days": 0,
            "items": [
                ("keycraft-mech-pro-tkl", 1, "Tactile Brown"),
                ("aeropod-tws-earbuds-pro", 1, "Pearl White"),
            ],
            "events": [
                {"status": "placed", "title": "Order Placed (Cash on Delivery)", "location": "Austin, TX", "detail": "COD order verified via SMS", "offset_hours": -2},
                {"status": "confirmed", "title": "Preparing Shipment", "location": "Dallas FC Hub", "detail": "Awaiting warehouse pick & pack", "offset_hours": -1},
            ],
        },
    ]

    for ord_spec in sample_orders:
        subtotal = 0.0
        item_rows: list[OrderItem] = []
        for slug, qty, variant in ord_spec["items"]:
            p = products_by_slug[slug]
            line_total = round(p.price * qty, 2)
            subtotal += line_total
            item_rows.append(
                OrderItem(
                    product_id=p.id,
                    product_title=p.title,
                    product_slug=p.slug,
                    sku=p.sku,
                    image_url=p.image_url,
                    unit_price=p.price,
                    mrp=p.mrp,
                    quantity=qty,
                    selected_variant=variant,
                    line_total=line_total,
                    return_window_days=p.return_window_days,
                    warranty_months=p.warranty_months,
                )
            )

        tax = round(subtotal * 0.08, 2)
        total = round(subtotal + tax, 2)
        created_at = now - timedelta(days=ord_spec["created_ago_days"])
        eta_str = (now + timedelta(days=ord_spec["eta_days"])).strftime("%a, %b %d")

        events = [
            {
                "status": ev["status"],
                "title": ev["title"],
                "location": ev["location"],
                "detail": ev["detail"],
                "timestamp": (now + timedelta(hours=ev["offset_hours"])).isoformat(),
            }
            for ev in ord_spec["events"]
        ]

        order = Order(
            id=uuid.uuid4(),
            order_number=ord_spec["order_number"],
            organization_id=organization_id,
            customer_name="Sarah Jenkins",
            customer_email="approver@nexora.example.com",
            customer_phone="+1-555-0192",
            shipping_address=default_addr,
            payment_method=ord_spec["payment_method"],
            payment_status=ord_spec["payment_status"],
            status=ord_spec["status"],
            subtotal=round(subtotal, 2),
            discount_amount=0.0,
            shipping_fee=0.0,
            tax_amount=tax,
            total_amount=total,
            carrier=ord_spec["carrier"],
            tracking_number=ord_spec["tracking_number"],
            estimated_delivery=eta_str,
            tracking_events=events,
            created_at=created_at,
            updated_at=now,
        )
        order.items = item_rows
        db.add(order)

    await db.commit()
