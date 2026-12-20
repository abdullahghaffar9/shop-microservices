from locust import HttpUser, between, task


class Shopper(HttpUser):
    wait_time = between(0.5, 1.5)

    @task(15)
    def browse(self):
        self.client.get("/")

    @task(4)
    def see_orders(self):
        self.client.get("/orders")

    @task(1)
    def buy(self):
        with self.client.post("/buy", {"product_id": 1, "quantity": 1}, catch_response=True) as r:
            if r.status_code == 409:   # sold out is a correct answer, not a failure
                r.success()
