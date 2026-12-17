# DukeVadis Gallery — Scaling Architecture

## Guiding Principles

- **Domain isolation**: one Django app per bounded context
- **Service layer**: business logic lives in `services.py`, not views or models
- **Events**: cross-cutting concerns (search indexing, notifications, analytics) use signals or a lightweight event bus
- **API-first**: all new features expose REST API; frontend is decoupled
- **Pluggability**: each new app can be enabled/disabled via settings
- **No circular imports**: apps depend on `gallery` only for the `Artwork` model; everything else is decoupled

---

## 1. Multi-Artist Support

### Problem
Currently a single `User` with `role="admin"` serves as the artist. Artist profile fields live on the User model. `Artwork` has no FK to artist.

### Solution: extract `Artist` as a first-class model

#### New model in `apps.accounts.models.py`

```python
class Artist(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="artist_profile",
    )
    display_name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=280, unique=True, blank=True)
    profile_picture = models.ImageField(...)
    bio = models.TextField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    website = models.URLField(blank=True)
    location = models.CharField(max_length=255, blank=True)
    instagram_handle = models.CharField(max_length=50, blank=True)
    years_experience = models.PositiveIntegerField(default=0)
    specialty = models.CharField(max_length=100, blank=True)
    is_approved = models.BooleanField(default=False)
    commission_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0.90)
    created_at = models.DateTimeField(auto_now_add=True)
```

#### Migrate data from `User` → `Artist`

- Data migration runs on deploy: for every `User` with `role="admin"`, create an `Artist` profile.
- Deprecated fields on `User` (`profile_picture`, `bio`, `phone`, etc.) are kept but ignored going forward.

#### Add `artist` FK to `Artwork`

```python
# In Artwork model
artist = models.ForeignKey(
    "accounts.Artist",
    on_delete=models.SET_NULL,
    null=True,
    blank=True,
    related_name="artworks",
)
```

- Migration sets `artist` to the admin user's `Artist` profile for all existing artworks.

#### Artist-specific URLs

```
/artists/                          -> ArtistDirectoryView
/artists/<slug:slug>/              -> ArtistDetailView (replaces /profile/)
/artists/<slug:slug>/artworks/     -> ArtistArtworksView (filtered list)
/dashboard/artists/                -> Admin: manage artists
/dashboard/artists/<pk>/           -> Admin: artist detail (commission, payouts)
```

#### Artist dashboard per-artist

- Each artist gets their own dashboard scoped to their artworks/orders.
- Super admin sees a master dashboard with aggregate KPIs + per-artist breakdown.

#### API

```python
# apps/accounts/api/serializers.py
class ArtistSerializer(serializers.ModelSerializer):
    class Meta:
        model = Artist
        fields = ["id", "display_name", "slug", "bio", "profile_picture", ...]
        read_only_fields = ["slug"]

# apps/gallery/api/serializers.py (update)
class ArtworkListSerializer:
    artist = ArtistSerializer(read_only=True)

# Endpoints
GET /api/artists/                    -> ArtistListAPIView
GET /api/artists/<slug>/             -> ArtistDetailAPIView
GET /api/artists/<slug>/artworks/    -> ArtistArtworksAPIView
```

---

## 2. Auctions

### New app: `apps.auctions`

```
apps/auctions/
    __init__.py
    models.py
    services.py
    admin.py
    urls.py
    views.py
    api/
        __init__.py
        serializers.py
        views.py
    templates/
        auctions/
            list.html
            detail.html
            bid_history.html
```

### Models

```python
class Auction(models.Model):
    STATUS_CHOICES = [
        ("upcoming", "Upcoming"),
        ("live", "Live"),
        ("ended", "Ended"),
        ("cancelled", "Cancelled"),
    ]

    artwork = models.OneToOneField("gallery.Artwork", on_delete=models.CASCADE, related_name="auction")
    artist = models.ForeignKey("accounts.Artist", on_delete=models.CASCADE, related_name="auctions")
    reserve_price = models.DecimalField(max_digits=12, decimal_places=2)
    starting_bid = models.DecimalField(max_digits=12, decimal_places=2)
    increment_amount = models.DecimalField(max_digits=8, decimal_places=2, default=50)
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="upcoming")
    extended_by = models.DurationField(null=True, blank=True)  # soft-close extension
    currency = models.CharField(max_length=3, default="GBP")

    winner = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="won_auctions",
    )
    winning_bid = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    settled = models.BooleanField(default=False)  # payment collected

    class Meta:
        ordering = ["-start_time"]

    @property
    def is_live(self):
        return self.start_time <= now() <= self.end_time and self.status == "live"

    @property
    def current_bid(self):
        return self.bids.order_by("-amount").first()

    def place_bid(self, user, amount):
        # delegated to AuctionService
        from .services import AuctionService
        return AuctionService.place_bid(self, user, amount)


class Bid(models.Model):
    auction = models.ForeignKey(Auction, on_delete=models.CASCADE, related_name="bids")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bids")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    is_auto_bid = models.BooleanField(default=False)
    max_auto_bid = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-amount"]

    def __str__(self):
        return f"£{self.amount} on {self.auction.artwork.title}"


class AuctionWatchlist(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="auction_watchlist")
    auction = models.ForeignKey(Auction, on_delete=models.CASCADE, related_name="watchers")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ["user", "auction"]
```

### Services (`services.py`)

```python
class AuctionService:

    @staticmethod
    def place_bid(auction, user, amount):
        # Validate auction is live
        # Validate amount >= current_bid + increment
        # Handle auto-bidding logic
        # Send outbid notification (async via event bus)
        # Check soft-close extension
        # Return Bid or raise exception

    @staticmethod
    def settle_auction(auction):
        # Mark winner, create Order, trigger payment, mark settled

    @staticmethod
    def close_expired():
        # Cron: find auctions past end_time, mark ended, settle
```

### URLs

```
/auctions/                          -> AuctionListView
/auctions/<int:pk>/                 -> AuctionDetailView
/auctions/<int:pk>/bid              -> PlaceBidView (POST + AJAX WebSocket)
/auctions/<int:pk>/watch            -> ToggleWatchView
/api/auctions/                      -> AuctionListAPIView
/api/auctions/<int:pk>/             -> AuctionDetailAPIView
/api/auctions/<int:pk>/bids/        -> BidListAPIView
```

### Real-time via Django Channels

- WebSocket endpoint: `ws://<host>/ws/auctions/<pk>/`
- Sends bid-updated events to all connected clients
- Consumer broadcasts new bid amount, bidder alias, and countdown updates

### Admin

- AuctionAdmin: list filters (status, artist), inline bids, manual settle action
- Cron: `manage.py close_expired_auctions` runs every minute

---

## 3. NFT Integration

### New app: `apps.nft`

```
apps/nft/
    __init__.py
    models.py
    services.py
    admin.py
    urls.py
    views.py
    api/
        __init__.py
        serializers.py
        views.py
    blockchain/
        __init__.py
        base.py           # Abstract blockchain client
        ethereum.py       # Ethereum/EVM implementation (web3.py)
        polygon.py        # Polygon implementation
    templates/
        nft/
            mint.html
            verify.html
            portfolio.html
```

### Models

```python
class Blockchain(models.Model):
    """Supported blockchains — configurable via admin"""
    name = models.CharField(max_length=50)  # Ethereum, Polygon, Solana
    chain_id = models.IntegerField(unique=True)
    rpc_url = models.URLField()
    explorer_url = models.URLField()
    currency_symbol = models.CharField(max_length=10)  # ETH, MATIC
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Blockchain"
        verbose_name_plural = "Blockchains"


class NFTContract(models.Model):
    """Smart contract for a collection of NFTs"""
    STANDARD_CHOICES = [
        ("erc721", "ERC-721"),
        ("erc1155", "ERC-1155"),
    ]
    blockchain = models.ForeignKey(Blockchain, on_delete=models.CASCADE, related_name="contracts")
    name = models.CharField(max_length=255)
    symbol = models.CharField(max_length=10)
    standard = models.CharField(max_length=20, choices=STANDARD_CHOICES)
    address = models.CharField(max_length=255)  # contract address
    deploy_tx_hash = models.CharField(max_length=255, blank=True)
    royalty_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    metadata_base_uri = models.URLField(blank=True)
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)


class NFT(models.Model):
    """Tokenized artwork"""
    artwork = models.OneToOneField("gallery.Artwork", on_delete=models.CASCADE, related_name="nft")
    contract = models.ForeignKey(NFTContract, on_delete=models.SET_NULL, null=True, related_name="tokens")
    token_id = models.PositiveIntegerField(null=True, blank=True)
    token_uri = models.URLField(blank=True)  # IPFS / Arweave metadata URI
    mint_tx_hash = models.CharField(max_length=255, blank=True)
    owner_address = models.CharField(max_length=255, blank=True)
    provenance_hash = models.CharField(max_length=255, blank=True)  # SHA-256 of artwork metadata
    is_minted = models.BooleanField(default=False)
    is_listed_for_sale = models.BooleanField(default=False)
    sale_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    royalty_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    minted_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "NFT"
        verbose_name_plural = "NFTs"
        unique_together = ["contract", "token_id"]

    def verify_ownership(self):
        """Check on-chain ownership via blockchain client"""
        client = self.contract.blockchain.get_client()
        return client.verify_owner(self.contract.address, self.token_id, self.owner_address)


class NFTMetadata(models.Model):
    """Structured metadata compliant with OpenSea / ERC-721 metadata standard"""
    nft = models.OneToOneField(NFT, on_delete=models.CASCADE, related_name="metadata")
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    image_uri = models.URLField(help_text="IPFS / Arweave URI of artwork image")
    animation_uri = models.URLField(blank=True, help_text="For 3D models, video, etc.")
    external_url = models.URLField(blank=True)
    attributes = models.JSONField(default=list, blank=True)  # traits/attributes
    pinned_at = models.DateTimeField(null=True, blank=True)   # when pinned to IPFS/Arweave
```

### Services (`services.py`)

```python
class NFTService:

    @staticmethod
    def prepare_metadata(artwork, blockchain):
        # Generate JSON metadata compliant with ERC-721 standard
        # Upload to IPFS via Pinata or web3.storage
        # Return token_uri

    @staticmethod
    def mint(artwork, blockchain):
        # 1. prepare_metadata()
        # 2. Call blockchain client to call mint() on contract
        # 3. Create NFT record with tx_hash, token_id
        # 4. Emit nft_minted event
        # Return NFT instance

    @staticmethod
    def verify_provenance(artwork):
        # Compare on-chain metadata hash with local hash
        # Return verification result

    @staticmethod
    def sync_ownership(nft):
        # Check current owner on-chain, update owner_address
```

### Blockchain clients (`blockchain/`)

```python
# base.py
class BaseBlockchainClient(ABC):
    @abstractmethod
    def get_contract(self, address, abi): ...
    @abstractmethod
    def mint_token(self, contract_address, to_address, token_uri): ...
    @abstractmethod
    def verify_owner(self, contract_address, token_id, expected_owner): ...
    @abstractmethod
    def get_transaction_receipt(self, tx_hash): ...

# ethereum.py
class EthereumClient(BaseBlockchainClient):
    def __init__(self, rpc_url):
        from web3 import Web3
        self.w3 = Web3(Web3.HTTPProvider(rpc_url))

    def mint_token(self, contract_address, to_address, token_uri):
        # Build and sign contract transaction
        # Return tx_hash
```

### URLs

```
/nft/artworks/<slug>/               -> NFTDetailView (provenance, verify)
/nft/artworks/<slug>/mint            -> MintNFTView (POST)
/api/nft/artworks/<slug>/            -> NFTDetailAPIView
/api/nft/artworks/<slug>/mint        -> MintNFTAPIView
/api/nft/verify/<slug>/              -> VerifyProvenanceAPIView
```

### Admin

- BlockchainAdmin: manage RPC URLs, chain IDs
- NFTContractAdmin: deploy tracking, verification
- NFTAdmin: list with mint status, bulk verify ownership action

---

## 4. Virtual Exhibitions

### New app: `apps.virtual_exhibitions`

```
apps/virtual_exhibitions/
    __init__.py
    models.py
    services.py
    admin.py
    urls.py
    views.py
    api/
        __init__.py
        serializers.py
        views.py
    templates/
        virtual_exhibitions/
            list.html
            room.html       # 3D viewer embedding page
            detail.html
```

### Models

```python
class VirtualExhibition(models.Model):
    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=280, unique=True, blank=True)
    description = CKEditor5Field(blank=True)
    curator = models.ForeignKey("accounts.Artist", on_delete=models.SET_NULL, null=True)
    cover_image = models.ImageField(upload_to="virtual_exhibitions/", blank=True)
    background_music = models.FileField(upload_to="virtual_exhibitions/music/", blank=True)
    ambient_color = models.CharField(max_length=7, default="#1a1a2e", help_text="Hex color for environment")
    is_active = models.BooleanField(default=False)
    is_featured = models.BooleanField(default=False)
    start_date = models.DateTimeField(null=True, blank=True)
    end_date = models.DateTimeField(null=True, blank=True)
    max_visitors = models.PositiveIntegerField(default=50)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class ExhibitionRoom(models.Model):
    """A room/hall within a virtual exhibition"""
    exhibition = models.ForeignKey(
        VirtualExhibition,
        on_delete=models.CASCADE,
        related_name="rooms",
    )
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)
    wall_color = models.CharField(max_length=7, default="#2a2a3e")
    floor_texture = models.CharField(max_length=100, blank=True, help_text="URL or CSS gradient")
    lighting_intensity = models.FloatField(default=1.0)
    spawn_position = models.JSONField(
        default=dict,
        help_text='{"x": 0, "y": 0, "z": 5} — viewer spawn point',
    )

    class Meta:
        ordering = ["order"]


class WallArtwork(models.Model):
    """Artwork placement on a specific wall in a room"""
    room = models.ForeignKey(
        ExhibitionRoom,
        on_delete=models.CASCADE,
        related_name="wall_artworks",
    )
    artwork = models.ForeignKey("gallery.Artwork", on_delete=models.CASCADE)
    wall_index = models.PositiveIntegerField(help_text="0=front, 1=right, 2=back, 3=left")

    # Positioning within the wall (normalized 0-1)
    position_x = models.FloatField(default=0.5)
    position_y = models.FloatField(default=0.5)
    scale = models.FloatField(default=1.0)
    rotation = models.FloatField(default=0.0, help_text="Z-rotation in degrees")

    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["room", "wall_index", "order"]


class VisitorSession(models.Model):
    """Tracks a visitor's session in a virtual exhibition"""
    exhibition = models.ForeignKey(VirtualExhibition, on_delete=models.CASCADE, related_name="visitor_sessions")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    session_key = models.CharField(max_length=40)
    entered_at = models.DateTimeField(auto_now_add=True)
    exited_at = models.DateTimeField(null=True, blank=True)
    duration_seconds = models.PositiveIntegerField(default=0)
    artworks_viewed = models.ManyToManyField("gallery.Artwork", through="ArtworkViewEvent")


class ArtworkViewEvent(models.Model):
    """Which artwork a visitor looked at and for how long"""
    visitor_session = models.ForeignKey(VisitorSession, on_delete=models.CASCADE)
    artwork = models.ForeignKey("gallery.Artwork", on_delete=models.CASCADE)
    viewed_at = models.DateTimeField(auto_now_add=True)
    view_duration = models.FloatField(default=0, help_text="Seconds the artwork was in focus")
```

### 3D Viewer Integration

- Frontend uses **Three.js** (via React/Vue component or vanilla) loaded in `/room/<pk>/`
- Exhibition data served as JSON via API: `GET /api/virtual-exhibitions/<pk>/rooms/`
- The 3D scene builder renders rooms, places artwork images on walls, handles navigation
- Optional: WebSocket for real-time visitor count overlay

### URLs

```
/virtual-exhibitions/               -> VirtualExhibitionListView
/virtual-exhibitions/<slug>/        -> VirtualExhibitionDetailView
/virtual-exhibitions/<slug>/enter   -> RoomView (embeds 3D viewer)
/api/virtual-exhibitions/           -> List API
/api/virtual-exhibitions/<pk>/rooms/ -> Room data with artwork placements
```

### Admin

- VirtualExhibitionAdmin: activate/deactivate, schedule
- ExhibitionRoomAdmin: inline artwork placements
- VisitorSessionAdmin: basic stats, no PII exposure

---

## 5. AI Art Recommendations

### New app: `apps.recommendations`

```
apps/recommendations/
    __init__.py
    models.py
    engine.py         # ML inference layer
    pipeline.py       # Training pipeline
    services.py
    admin.py
    api/
        __init__.py
        serializers.py
        views.py
    management/
        commands/
            train_embeddings.py
```

### Models

```python
class UserInteraction(models.Model):
    """Track every meaningful user-artwork interaction for training"""
    INTERACTION_TYPES = [
        ("view", "View"),
        ("favorite", "Favorite"),
        ("cart_add", "Added to Cart"),
        ("purchase", "Purchased"),
        ("inquiry", "Inquiry"),
        ("share", "Shared"),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True)
    session_key = models.CharField(max_length=40, blank=True, db_index=True)
    artwork = models.ForeignKey("gallery.Artwork", on_delete=models.CASCADE, related_name="interactions")
    interaction_type = models.CharField(max_length=20, choices=INTERACTION_TYPES)
    weight = models.FloatField(default=1.0)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["user", "interaction_type"]),
            models.Index(fields=["artwork", "interaction_type"]),
        ]
        verbose_name = "User Interaction"
        verbose_name_plural = "User Interactions"


class ArtworkEmbedding(models.Model):
    """Precomputed embedding vector for similarity search"""
    artwork = models.OneToOneField("gallery.Artwork", on_delete=models.CASCADE, related_name="embedding")
    embedding = models.JSONField()  # list of floats
    model_version = models.CharField(max_length=50)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Artwork Embedding"
        verbose_name_plural = "Artwork Embeddings"


class RecommendationLog(models.Model):
    """Log recommendations served for A/B testing"""
    RECOMMENDER_TYPES = [
        ("collaborative", "Collaborative Filtering"),
        ("content_based", "Content-Based"),
        ("hybrid", "Hybrid"),
        ("trending", "Trending"),
        ("similar", "Similar Items"),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True)
    session_key = models.CharField(max_length=40, blank=True)
    artwork = models.ForeignKey("gallery.Artwork", on_delete=models.CASCADE)
    recommender_type = models.CharField(max_length=30, choices=RECOMMENDER_TYPES)
    score = models.FloatField()
    position = models.PositiveIntegerField()
    clicked = models.BooleanField(default=False)
    served_at = models.DateTimeField(auto_now_add=True)
```

### Engine (`engine.py`)

Three-tier recommendation engine:

```python
class RecommendationEngine:

    @staticmethod
    def content_based(artwork, max_results=8):
        """
        Uses image embeddings + metadata embeddings.
        - Extracts CLIP embeddings from artwork images (via ONNX runtime)
        - Computes cosine similarity in embedding space
        - Fallback: weighted tag/category similarity
        """
        ...

    @staticmethod
    def collaborative(user, max_results=8):
        """
        Matrix factorization or nearest-neighbor on interaction matrix.
        - Uses `UserInteraction` data
        - Implicit feedback weighting: purchase > favorite > view
        - Cold-start: fallback to trending
        """
        ...

    @staticmethod
    def hybrid(user, artwork, max_results=8):
        """
        Weighted blend of content_based + collaborative.
        """
        ...

    @staticmethod
    def trending(days=7, max_results=8):
        """
        Highest interaction volume + velocity in the last N days.
        Score = views * 1 + favorites * 5 + cart_adds * 10 + purchases * 50
        Decay = e^(-days_ago / decay_halflife)
        """
        ...
```

### Pipeline (`pipeline.py`)

```python
class TrainingPipeline:
    """Run as daily cron job via management command"""

    @staticmethod
    def compute_all_embeddings():
        """
        For each artwork:
        1. Load main_image, resize, normalize
        2. Run through ONNX CLIP model → embedding vector
        3. Store in ArtworkEmbedding
        """

    @staticmethod
    def train_collaborative_model():
        """
        1. Build user-item interaction matrix from UserInteraction
        2. Train implicit ALS model
        3. Store model artifacts in media/models/
        """
```

### Management command

```python
# management/commands/train_embeddings.py
class Command(BaseCommand):
    def handle(self, *args, **kwargs):
        TrainingPipeline.compute_all_embeddings()
        TrainingPipeline.train_collaborative_model()
        self.stdout.write("Recommendation models trained.")
```

### Signals integration

```python
# apps/recommendations/signals.py
@receiver(post_save, sender=Artwork)
def update_embedding_on_artwork_change(sender, instance, **kwargs):
    # Async task: recompute embedding for this artwork
    ...

@receiver([post_save, post_delete], sender=Favorite)
@receiver(post_save, sender=OrderItem)
def log_interaction(sender, instance, **kwargs):
    # Convert Favorites + Purchases into UserInteraction records
    ...
```

### Migration from legacy recommendations

- Existing `apps/gallery/recommendations.py` is deprecated.
- `recommend_similar()` → `RecommendationEngine.content_based()` via migration shim.
- Remove old file after next deploy.

### URLs

```
/api/recommendations/similar/<slug>/  -> Content-based
/api/recommendations/for-you/         -> Personalized (collaborative or hybrid)
/api/recommendations/trending/        -> Trending
/api/interactions/                    -> Log user interaction (POST)
```

### Third-party dependencies

```
# requirements.txt additions
numpy
scikit-learn
onnxruntime
transformers          # CLIP model
sentence-transformers
```

---

## 6. International Shipping

### Extend `apps.orders`

No new app — international shipping extends the existing `ShippingRate` and `Order` models.

### Models (additions to `apps.orders.models.py`)

```python
class ShippingZone(models.Model):
    name = models.CharField(max_length=100)  # UK, EU, North America, Rest of World
    code = models.CharField(max_length=10, unique=True)  # UK, EU, NA, ROW
    countries = models.JSONField(default=list, help_text='["GB", "DE", "FR", ...]')
    is_active = models.BooleanField(default=True)
    requires_customs = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]
        verbose_name = "Shipping Zone"
        verbose_name_plural = "Shipping Zones"

    def __str__(self):
        return self.name


class ShippingRate(models.Model):
    # Existing fields...
    zone = models.ForeignKey(
        ShippingZone, on_delete=models.CASCADE,
        null=True, blank=True, related_name="rates",
    )
    # Existing: name, description, price, estimated_days, is_active, order
    # New:
    weight_min = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True, help_text="kg")
    weight_max = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True, help_text="kg")
    price = models.DecimalField(max_digits=8, decimal_places=2)
    # Keep existing fields

    class Meta:
        ordering = ["zone", "order", "price"]


class CustomsInfo(models.Model):
    """Stored per-order for international shipments"""
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name="customs")
    hs_code = models.CharField(max_length=12, blank=True, help_text="Harmonized System code")
    origin_country = models.CharField(max_length=2, default="GB")
    contents_type = models.CharField(
        max_length=30,
        choices=[("merchandise", "Merchandise"), ("gift", "Gift"), ("documents", "Documents"), ("return", "Return")],
        default="merchandise",
    )
    customs_value = models.DecimalField(max_digits=12, decimal_places=2)
    insurance_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
```

### Multi-currency pricing

```python
class Currency(models.Model):
    code = models.CharField(max_length=3, unique=True)  # GBP, USD, EUR
    symbol = models.CharField(max_length=5)
    exchange_rate = models.DecimalField(max_digits=10, decimal_places=6, help_text="1 base_currency = X this")
    is_base = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    def convert(self, amount_in_base):
        return amount_in_base * self.exchange_rate


# Update Artwork
class Artwork(models.Model):
    currency = models.CharField(max_length=3, default="GBP")  # New field

# Update Order
class Order(models.Model):
    currency = models.CharField(max_length=3, default="GBP")  # New field
    exchange_rate = models.DecimalField(max_digits=10, decimal_places=6, null=True, blank=True)
    customs = models.OneToOneField(CustomsInfo, on_delete=models.SET_NULL, null=True, blank=True)
```

### Services (`apps/orders/services.py`)

```python
class ShippingService:

    @staticmethod
    def get_available_rates(country_code, weight=None):
        zone = ShippingZone.objects.filter(
            countries__contains=country_code, is_active=True
        ).first()
        if not zone:
            return ShippingRate.objects.none()
        qs = ShippingRate.objects.filter(zone=zone, is_active=True)
        if weight is not None:
            qs = qs.filter(
                models.Q(weight_min__isnull=True) | models.Q(weight_min__lte=weight),
                models.Q(weight_max__isnull=True) | models.Q(weight_max__gte=weight),
            )
        return qs

    @staticmethod
    def calculate_customs(order):
        country = order.shipping_country
        zone = ShippingZone.objects.filter(countries__contains=country).first()
        if zone and zone.requires_customs:
            # Calculate duties based on HS code, value, origin
            ...

    @staticmethod
    def generate_label(order):
        # Integrate with ShipStation, Shippo, or Easyship API
        ...


class CurrencyService:

    @staticmethod
    def convert(amount, from_currency, to_currency):
        if from_currency == to_currency:
            return amount
        rate = Currency.objects.get(code=to_currency).exchange_rate / \
               Currency.objects.get(code=from_currency).exchange_rate
        return round(amount * rate, 2)

    @staticmethod
    def refresh_rates():
        """Daily cron: fetch live rates from Open Exchange Rates API"""
        ...
```

### Cart/checkout integration

```
GET /orders/cart/  -> detect visitor country via IP geolocation (GeoIP2)
                     → show only available shipping rates for that zone
                     → show prices in local currency (via JS conversion or server-side)
```

### URLs

```
/api/currencies/                    -> CurrencyListAPIView
/api/shipping/rates/                -> ShippingRateAPIView (accepts ?country=GB)
/api/orders/<pk>/label              -> GenerateShippingLabelAPIView
```

---

## Application Map (After)

```
apps/
    accounts/          # User + Artist models, auth
    gallery/           # Artwork, Collection, Exhibition, profile content
    orders/            # Cart, Checkout, Orders, Shipping, Currency
    dashboard/         # Admin panel (multi-artist aware)
    auctions/          # NEW: auction engine
    nft/               # NEW: tokenization + blockchain
    virtual_exhibitions/ # NEW: 3D exhibition spaces
    recommendations/   # NEW: AI recommendations + interaction tracking
```

### Dependency graph

```
accounts: — (no local deps)
gallery: depends on accounts.Artist (new FK)
orders: depends on gallery.Artwork, accounts.User
dashboard: depends on all apps (aggregate views)
auctions: depends on gallery.Artwork, accounts.Artist, accounts.User, orders.Order
nft: depends on gallery.Artwork
virtual_exhibitions: depends on gallery.Artwork, accounts.Artist
recommendations: depends on gallery.Artwork, accounts.User, orders.OrderItem (via signal)

No circular dependencies ✓
```

### Settings additions (`config/settings/base.py`)

```python
INSTALLED_APPS += [
    "apps.auctions",
    "apps.nft",
    "apps.virtual_exhibitions",
    "apps.recommendations",
    "channels",           # For WebSocket auction updates
]

ASGI_APPLICATION = "config.asgi.application"
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {"hosts": [config("REDIS_URL", default="redis://localhost:6379")]},
    },
}

# Currency / Shipping
OPEN_EXCHANGE_RATES_API_KEY = config("OPEN_EXCHANGE_RATES_API_KEY", default="")

# IP Geolocation
GEOIP_PATH = config("GEOIP_PATH", default=BASE_DIR / "geoip")
```

### Infrastructure additions

| Service | Purpose |
|---|---|
| Redis | Channel layer (auctions), cache, task queue |
| Celery (optional) | Async embedding computation, email dispatch |
| PostgreSQL (already supported) | Production DB |
| IPFS node / Pinata | NFT metadata storage |

---

## Migration Path

### Phase 1: Foundation (week 1)
1. Extract `Artist` model, data migration from User
2. Add `artist` FK to Artwork, backfill
3. Update `ArtistProfileView` → `ArtistDetailView(slug=slug)`
4. Per-artist dashboard scoping

### Phase 2: Auctions (week 2)
1. Create `apps/auctions` with models + services
2. Auction CRUD admin
3. Place bid view + WebSocket endpoint
4. Settle + Order creation flow

### Phase 3: International Shipping (week 3)
1. `ShippingZone`, `Currency` models
2. `ShippingService` with zone-based rate lookup
3. CustomsInfo + checkout integration
4. Currency conversion in templates + API

### Phase 4: AI Recommendations (week 4)
1. `UserInteraction` tracking via signals
2. `ArtworkEmbedding` + training pipeline
3. CLIP image embeddings (ONNX)
4. Replace legacy `recommendations.py`

### Phase 5: Virtual Exhibitions (week 5)
1. Models for rooms, wall placements
2. API endpoint serving room data
3. Three.js frontend component
4. Visitor session tracking

### Phase 6: NFT (week 6)
1. Blockchain models + Ethereum client
2. Metadata preparation + IPFS pinning
3. Mint flow (admin-initiated)
4. Provenance verification page

---

## Cross-Cutting Concerns

### Event Bus (lightweight)

```python
# apps/core/events.py — create new apps/core/ app
class EventBus:
    handlers = {}

    @classmethod
    def register(cls, event_type):
        def wrapper(handler):
            cls.handlers.setdefault(event_type, []).append(handler)
            return handler
        return wrapper

    @classmethod
    def emit(cls, event_type, **kwargs):
        for handler in cls.handlers.get(event_type, []):
            handler(**kwargs)

# Usage
@EventBus.register("order.placed")
def send_order_confirmation(order_id, **kwargs):
    order = Order.objects.get(pk=order_id)
    send_order_status_email(order, "confirmed")

@EventBus.register("order.placed")
def log_interaction_from_order(order_id, **kwargs):
    order = Order.objects.get(pk=order_id)
    for item in order.order_items.all():
        UserInteraction.objects.create(...)
```

### API versioning

```python
# URL structure
/api/v1/artworks/
/api/v1/auctions/
/api/v2/...

# Or via content negotiation / Accept header
```

### Caching

```python
# Redis-based caching for:
# - Gallery list pages (cache key = category + page)
# - Artist directory
# - Shipping rates (cache zone lookups)
# - Currency exchange rates (long TTL, refreshed by cron)
```

### Search

- Replace `icontains` with Django's `SearchVector` / `SearchQuery` (PostgreSQL) or Meilisearch
- Index: artworks, artists, collections, exhibitions
- Search endpoint: `GET /api/search/?q=`

### Monitoring

- Django Silk for request profiling (dev)
- Sentry for error tracking (prod)
- Structured logging via structlog

---

## Files Changed / Created Summary

| File | Action |
|---|---|
| `apps/accounts/models.py` | Add Artist model, migrate fields from User |
| `apps/accounts/admin.py` | Add ArtistAdmin |
| `apps/accounts/api/serializers.py` | Add ArtistSerializer |
| `apps/gallery/models.py` | Add `artist` FK to Artwork |
| `apps/gallery/views.py` | Update ArtistProfileView to slug-based lookup |
| `apps/orders/models.py` | Add ShippingZone, CustomsInfo, Currency; extend ShippingRate |
| `apps/orders/services.py` | Add ShippingService, CurrencyService |
| `apps/orders/urls.py` | Add currency/shipping API routes |
| `config/settings/base.py` | Add new apps, Channels, Redis |
| `config/asgi.py` | Add Channels ASGI wrapper |
| `config/urls.py` | Add new app includes |
| `apps/auctions/` (new) | Full app: models, services, views, API, templates, admin |
| `apps/nft/` (new) | Full app: models, services, blockchain clients, API, admin |
| `apps/virtual_exhibitions/` (new) | Full app: models, services, API, 3D viewer, admin |
| `apps/recommendations/` (new) | Full app: models, engine, pipeline, signals, API, admin |
| `apps/auctions/` | `services.py` for bid logic, settlement |
| `apps/nft/` | `services.py` for metadata, minting, verification |
| `apps/nft/blockchain/` | `base.py`, `ethereum.py`, `polygon.py` |
| `apps/virtual_exhibitions/` | `services.py` for room builder, visitor tracking |
| `apps/recommendations/` | `engine.py` (CLIP + collaborative), `pipeline.py` (training) |
