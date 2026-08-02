package com.acme.payments.api;
public record AuthRequest(String orderId, double amount) {}
