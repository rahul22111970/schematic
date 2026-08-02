package com.acme.orders.client;
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.PostMapping;

@FeignClient(name = "payments-service")
public interface PaymentClient {
    @PostMapping("/api/payments/authorize")
    void authorize(String orderId, double amount);
}
