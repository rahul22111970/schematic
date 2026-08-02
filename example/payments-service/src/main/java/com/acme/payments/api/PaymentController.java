package com.acme.payments.api;
import org.springframework.web.bind.annotation.*;
import com.acme.payments.service.PaymentService;

@RestController
@RequestMapping("/api/payments")
public class PaymentController {
    private final PaymentService paymentService;

    public PaymentController(PaymentService paymentService) { this.paymentService = paymentService; }

    @PostMapping("/authorize")
    public void authorize(@RequestBody AuthRequest request) {
        paymentService.authorize(request);
    }
}
