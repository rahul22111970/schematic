package com.acme.orders.repo;
import org.springframework.data.jpa.repository.JpaRepository;
import com.acme.orders.domain.Order;
public interface OrderRepository extends JpaRepository<Order, String> {
}
