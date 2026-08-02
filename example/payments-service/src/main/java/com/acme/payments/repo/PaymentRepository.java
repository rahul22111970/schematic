package com.acme.payments.repo;
import org.springframework.data.jpa.repository.JpaRepository;
import com.acme.payments.domain.Payment;
public interface PaymentRepository extends JpaRepository<Payment, String> {
}
