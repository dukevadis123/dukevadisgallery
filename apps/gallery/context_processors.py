from django.conf import settings

from .models import CategoryChoices
from .seo import build_meta


def social_links(request):
    try:
        from apps.accounts.models import User
        profile = User.objects.filter(role="admin", is_active=True).first()
    except Exception:
        profile = None

    if not profile:
        return {"social_links": {}}

    return {
        "social_links": {
            "youtube": profile.youtube_url,
            "rumble": profile.rumble_url,
            "x": profile.x_url,
            "instagram": profile.instagram_url or (
                f"https://instagram.com/{profile.instagram_handle}"
                if profile.instagram_handle else ""
            ),
            "facebook": profile.facebook_url,
        }
    }


def categories(request):
    return {"categories": CategoryChoices.choices}


def seo_meta(request):
    meta = build_meta(request)
    return {"meta": meta}


def cart_count(request):
    try:
        from apps.orders.models import Cart, CartItem
    except ImportError:
        return {"cart_count": 0}
    
    try:
        if request.user.is_authenticated:
            cart = Cart.objects.filter(user=request.user).first()
        else:
            session_key = request.session.session_key
            if session_key:
                cart = Cart.objects.filter(session_key=session_key, user__isnull=True).first()
            else:
                cart = None
        
        if cart:
            return {"cart_count": cart.total_items}
    except Exception:
        pass
    
    return {"cart_count": 0}