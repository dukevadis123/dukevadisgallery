from django.conf import settings

from .models import CategoryChoices
from .seo import build_meta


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