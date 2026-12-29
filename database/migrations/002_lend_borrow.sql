-- =============================================================================
-- Migration 002: Lend & Borrow
-- Adds the debts table. Safe to run more than once.
-- =============================================================================

USE `personal_expense_tracker`;

-- -----------------------------------------------------------------------------
-- Table: debts (Lend & Borrow movements per person)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `debts` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `user_id` INT UNSIGNED NOT NULL,
    `person_name` VARCHAR(60) NOT NULL,
    `kind` VARCHAR(20) NOT NULL,
    `amount` DECIMAL(12, 2) NOT NULL,
    `note` VARCHAR(150) NULL,
    `entry_date` DATE NOT NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `idx_debts_user_date` (`user_id`, `entry_date`),
    CONSTRAINT `fk_debts_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT `chk_debts_amount_positive`
        CHECK (`amount` > 0),
    CONSTRAINT `chk_debts_kind_valid`
        CHECK (`kind` IN ('lent', 'borrowed', 'got_back', 'paid_back'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
