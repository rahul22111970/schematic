package com.acme.orders.domain;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;

@Entity
@Table(name = "orders")
public class Order {
    private String id;
    private String customerId;
    private String status;

    public String getId() { return id; }
    public String getStatus() { return status; }
}
