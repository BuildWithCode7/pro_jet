# Virtual Trial Room

Start the two existing launchers and open /fashion-studio. The store chat page and navigation link to it. Try “blue shirt with black jeans under ₹9,000”. Choose a size and waist, then select Find outfits. Keep one item to change the other. Clear incompatible colour or style preferences before searching again.

## Data and limits

The authenticated /api/v1/store/outfits route uses the current organisation’s catalog. The stylist pairs a shirt or hoodie with jeans and returns up to three looks. Only listings with reviewed photos in PALETTE qualify. When adding a listing, check its slug, JPG, variants and pictured colour in the studio. Inventory is product-level. A generated preview does not establish fit.

## Local Intel Arc mode

The default preview posts re-encoded JPEGs to the loopback development server. Each garment runs in an offline worker. The diffusion network uses Intel XPU BF16 and preprocessing runs on CPU. Fast uses 432 × 288 and 10 steps, detail uses 864 × 576 and 20 steps. Completed previews are cached in page memory. Removing the photo or switching providers clears the cache.

This Windows workstation uses %LOCALAPPDATA%/ShopSphere/vton/env with PyTorch XPU, FASHN VTON 1.5, the FASHN human parser and ONNX Runtime. The existing start_backend.bat resumes missing public model files in the background when the environment is installed. Downloads go to vton/weights and are verified before use. Keep the backend open during download. A new machine needs a compatible runtime provisioned separately.

Cloud mode is optional. Selecting it requires fresh consent and sends images to the public FASHN demo. It has separate quotas and retention policies. There is no automatic fallback.

## Optional FashionCLIP index

The default ranker uses catalog metadata and colour contrast. To build visual tie-break scores from the catalog, run the following once from the project root with a Python environment containing PyTorch, Pillow and Transformers. It downloads the model (about 605 MB) unless a local model directory is supplied as an argument.

    python backend/scripts/index_fashion.py

The script writes backend/app/agents/fashion_scores.json. Rebuild after changing photos. No shopper photos are used. No GPU or model download is required at application startup.
