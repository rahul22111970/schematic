package com.acme.payments.service;
import org.springframework.stereotype.Service;
import com.acme.payments.repo.PaymentRepository;
import com.acme.payments.api.AuthRequest;
import com.acme.payments.domain.Payment;

@Service
public class PaymentService {
    private final PaymentRepository paymentRepository;

    public PaymentService(PaymentRepository paymentRepository) { this.paymentRepository = paymentRepository; }

    public void authorize(AuthRequest request) {
        Payment payment = new Payment();
        paymentRepository.save(payment);
    }
}
