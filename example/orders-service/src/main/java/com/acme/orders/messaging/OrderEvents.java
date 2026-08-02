package com.acme.orders.messaging;
import org.springframework.stereotype.Component;
import org.springframework.kafka.core.KafkaTemplate;
import com.acme.orders.domain.Order;

@Component
public class OrderEvents {
    private final KafkaTemplate kafkaTemplate;

    public OrderEvents(KafkaTemplate kafkaTemplate) { this.kafkaTemplate = kafkaTemplate; }

    public void orderCreated(Order order) {
        kafkaTemplate.send("orders.created", order.getId());
    }
}
