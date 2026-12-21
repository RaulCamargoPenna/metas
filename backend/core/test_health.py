from django.test import SimpleTestCase


class HealthEndpointTests(SimpleTestCase):
    def test_health_is_public_and_returns_no_cache(self):
        response = self.client.get('/healthz')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status': 'ok'})
        self.assertEqual(response['Cache-Control'], 'no-store')
