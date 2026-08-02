package com.acme.orders.service;
import org.springframework.stereotype.Service;
import com.acme.orders.repo.OrderRepository;
import com.acme.orders.client.PaymentClient;
import com.acme.orders.messaging.OrderEvents;
import com.acme.orders.api.OrderRequest;
import com.acme.orders.api.OrderResponse;
import com.acme.orders.domain.Order;

@Service
public class OrderService {
    private final OrderRepository orderRepository;
    private final PaymentClient paymentClient;
    private final OrderEvents orderEvents;

    public OrderService(OrderRepository orderRepository, PaymentClient paymentClient, OrderEvents orderEvents) {
        this.orderRepository = orderRepository;
        this.paymentClient = paymentClient;
        this.orderEvents = orderEvents;
    }

    public OrderResponse createOrder(OrderRequest request) {
        Order order = new Order();
        orderRepository.save(order);
        paymentClient.authorize(order.getId(), request.amount());
        orderEvents.orderCreated(order);
        return new OrderResponse(order.getId(), "CREATED");
    }

    public OrderResponse findOrder(String id) {
        Order order = orderRepository.findById(id).orElseThrow();
        return new OrderResponse(order.getId(), order.getStatus());
    }
}
