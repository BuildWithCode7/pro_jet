# Virtual Trial Room

Start the two existing launchers and open /fashion-studio. The store chat page and navigation link to it. Try “blue shirt with black jeans under ₹9,000”. Choose a size and waist, then select Find outfits. Keep one item to change the other. Clear incompatible colour or style preferences before searching again.

## Data and limits

The authenticated /api/v1/store/outfits route uses the current organisation’s catalog. The stylist pairs a shirt or hoodie with jeans and returns up to three looks. Only listings with reviewed photos in PALETTE qualify. When adding a listing, check its slug, JPG, variants and pictured colour in the studio. Inventory is product-level. A generated preview does not establish fit.

The browser keeps the original photo in page memory. After explicit consent it re-encodes the photo, sends it directly to the public FASHN VTON 1.5 Space, then sends the jeans preview for a second pass with the top. The app backend never receives the photo. Removing the local photo or cancelling cannot erase remote files. Use non-sensitive sample photos. Shared GPU access, quotas and file retention are controlled by the external service. Use a private endpoint with reviewed retention controls before a customer rollout.

## Optional FashionCLIP index

The default ranker uses catalog metadata and colour contrast. To build visual tie-break scores from the catalog, run the following once from the project root with a Python environment containing PyTorch, Pillow and Transformers. It downloads the model (about 605 MB) unless a local model directory is supplied as an argument.

    python backend/scripts/index_fashion.py

The script writes backend/app/agents/fashion_scores.json. Rebuild after changing photos. No shopper photos are used. No GPU or model download is required at application startup.
