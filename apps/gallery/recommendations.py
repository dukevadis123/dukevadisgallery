from .models import Artwork


def compute_similarity(a, b):
    score = 0.0
    if a.category == b.category:
        score += 3.0
    if a.artwork_type == b.artwork_type:
        score += 2.0
    if a.medium and b.medium and a.medium.lower() == b.medium.lower():
        score += 1.0
    if abs(a.year_created - b.year_created) <= 5:
        score += 1.0
    if a.availability_status == b.availability_status:
        score += 0.5
    return score


def recommend_similar(artwork, max_results=8):
    candidates = Artwork.objects.filter(
        availability_status__in=["available", "reserved"],
    ).exclude(pk=artwork.pk)

    scored = [(c, compute_similarity(artwork, c)) for c in candidates]
    scored.sort(key=lambda x: -x[1])
    return [item for item, score in scored[:max_results] if score > 0]


def recommend_for_list(artwork_ids, max_results=8):
    if not artwork_ids:
        return Artwork.objects.filter(featured=True)[:max_results]

    artworks = list(Artwork.objects.filter(pk__in=artwork_ids))
    if not artworks:
        return Artwork.objects.filter(featured=True)[:max_results]

    exclude_ids = set(artwork_ids)
    candidates = Artwork.objects.filter(
        availability_status__in=["available", "reserved"],
    ).exclude(pk__in=exclude_ids)

    scored = []
    for c in candidates:
        total = sum(compute_similarity(a, c) for a in artworks) / len(artworks)
        scored.append((c, total))

    scored.sort(key=lambda x: -x[1])
    return [item for item, score in scored[:max_results] if score > 0]
