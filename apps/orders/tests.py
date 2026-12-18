from django.test import TestCase, override_settings


class StripeConfigurationTests(TestCase):
    @override_settings(STRIPE_SECRET_KEY="", STRIPE_PUBLISHABLE_KEY="")
    def test_checkout_redirects_when_stripe_is_not_configured(self):
        response = self.client.post("/orders/stripe/checkout/")

        self.assertRedirects(response, "/orders/cart/checkout/", fetch_redirect_response=False)

    def test_stripe_webhook_rejects_missing_signature(self):
        response = self.client.post(
            "/orders/webhook/stripe/",
            data=b"{}",
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE="invalid",
        )

        self.assertEqual(response.status_code, 400)
