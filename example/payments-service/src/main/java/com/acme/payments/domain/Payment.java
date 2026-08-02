package com.acme.payments.domain;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;

@Entity
@Table(name = "payments")
public class Payment {
    private String id;
    private String orderId;
}
