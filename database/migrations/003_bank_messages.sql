-- =============================================================================
-- Migration 003: Bank Messages
-- Adds bank_payments, payee_rules, and message_links. Safe to run more than once.
-- =============================================================================

USE `personal_expense_tracker`;

-- -----------------------------------------------------------------------------
-- Table: bank_payments (payments read from bank messages; no message text is kept)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `bank_payments` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `user_id` INT UNSIGNED NOT NULL,
    `ref_hash` CHAR(64) NOT NULL,
    `direction` VARCHAR(10) NOT NULL,
    `amount` DECIMAL(12, 2) NOT NULL,
    `payee` VARCHAR(100) NOT NULL,
    `payee_key` CHAR(64) NULL,
    `entry_date` DATE NOT NULL,
    `status` VARCHAR(10) NOT NULL,
    `reason` VARCHAR(120) NULL,
    `suggestion` VARCHAR(50) NULL,
    `transaction_id` INT UNSIGNED NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_bank_payments_ref` (`user_id`, `ref_hash`),
    KEY `idx_bank_payments_status` (`user_id`, `status`),
    KEY `idx_bank_payments_transaction` (`transaction_id`),
    CONSTRAINT `fk_bank_payments_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT `fk_bank_payments_transaction`
        FOREIGN KEY (`transaction_id`) REFERENCES `transactions` (`id`)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- Table: payee_rules (what the user chose for each payee)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `payee_rules` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `user_id` INT UNSIGNED NOT NULL,
    `payee_key` CHAR(64) NOT NULL,
    `choice` VARCHAR(50) NOT NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_payee_rules_key` (`user_id`, `payee_key`),
    CONSTRAINT `fk_payee_rules_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- Table: message_links (one secret phone link per user, stored as a hash)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `message_links` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `user_id` INT UNSIGNED NOT NULL,
    `token_hash` CHAR(64) NOT NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_message_links_user` (`user_id`),
    UNIQUE KEY `uq_message_links_token` (`token_hash`),
    CONSTRAINT `fk_message_links_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
