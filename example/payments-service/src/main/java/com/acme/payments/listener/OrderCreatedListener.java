package com.acme.payments.listener;
import org.springframework.stereotype.Component;
import org.springframework.kafka.annotation.KafkaListener;
import com.acme.payments.service.PaymentService;

@Component
public class OrderCreatedListener {
    private final PaymentService paymentService;

    public OrderCreatedListener(PaymentService paymentService) { this.paymentService = paymentService; }

    @KafkaListener(topics = "orders.created", groupId = "payments")
    public void onOrderCreated(String orderId) {
        paymentService.recordIncoming(orderId);
    }
}
