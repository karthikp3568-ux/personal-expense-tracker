-- =============================================================================
-- Personal Expense Tracker v3.0 - MySQL Database Initialization Script
-- Database : personal_expense_tracker
-- Engine   : InnoDB (ACID transactions & foreign-key integrity)
-- Charset  : utf8mb4 / utf8mb4_unicode_ci
-- =============================================================================

CREATE DATABASE IF NOT EXISTS `personal_expense_tracker`
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_unicode_ci;

USE `personal_expense_tracker`;

-- -----------------------------------------------------------------------------
-- Table: users
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `users` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `first_name` VARCHAR(50) NOT NULL,
    `last_name` VARCHAR(50) NOT NULL,
    `email` VARCHAR(120) NOT NULL,
    `username` VARCHAR(50) NOT NULL,
    `password_hash` VARCHAR(255) NOT NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_users_email` (`email`),
    UNIQUE KEY `uq_users_username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- Table: transactions (expenses)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `transactions` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `user_id` INT UNSIGNED NOT NULL,
    `amount` DECIMAL(12, 2) NOT NULL,
    `category` VARCHAR(50) NOT NULL,
    `description` VARCHAR(255) NOT NULL,
    `transaction_date` DATE NOT NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `idx_transactions_user_date` (`user_id`, `transaction_date`),
    KEY `idx_transactions_user_category` (`user_id`, `category`),
    KEY `idx_transactions_user_amount` (`user_id`, `amount`),
    CONSTRAINT `fk_transactions_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT `chk_transactions_amount_positive`
        CHECK (`amount` > 0),
    CONSTRAINT `chk_transactions_category_valid`
        CHECK (`category` IN (
            'Miscellaneous',
            'Food',
            'Transportation',
            'Groceries',
            'Clothing',
            'Household',
            'Rent',
            'Bills and Taxes',
            'Vacations'
        ))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- Table: budgets (monthly category or overall spending caps)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `budgets` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `user_id` INT UNSIGNED NOT NULL,
    `category` VARCHAR(50) NOT NULL,
    `monthly_limit` DECIMAL(12, 2) NOT NULL,
    `alert_threshold` INT UNSIGNED NOT NULL DEFAULT 80,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_budgets_user_category` (`user_id`, `category`),
    CONSTRAINT `fk_budgets_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT `chk_budgets_limit_positive`
        CHECK (`monthly_limit` > 0),
    CONSTRAINT `chk_budgets_threshold_range`
        CHECK (`alert_threshold` BETWEEN 10 AND 100)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- Table: income (track income sources for net cashflow & savings rate)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `income` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `user_id` INT UNSIGNED NOT NULL,
    `amount` DECIMAL(12, 2) NOT NULL,
    `source` VARCHAR(50) NOT NULL,
    `description` VARCHAR(255) NOT NULL,
    `income_date` DATE NOT NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `idx_income_user_date` (`user_id`, `income_date`),
    CONSTRAINT `fk_income_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT `chk_income_amount_positive`
        CHECK (`amount` > 0),
    CONSTRAINT `chk_income_source_valid`
        CHECK (`source` IN ('Salary', 'Freelance', 'Investment', 'Gift', 'Refund', 'Other'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- Table: recurring_expenses (scheduled bills & subscriptions)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `recurring_expenses` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `user_id` INT UNSIGNED NOT NULL,
    `amount` DECIMAL(12, 2) NOT NULL,
    `category` VARCHAR(50) NOT NULL,
    `description` VARCHAR(255) NOT NULL,
    `frequency` VARCHAR(20) NOT NULL,
    `kind` VARCHAR(20) NOT NULL DEFAULT 'expense',
    `next_due_date` DATE NOT NULL,
    `last_processed_date` DATE NULL,
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `idx_recurring_user_due` (`user_id`, `is_active`, `next_due_date`),
    CONSTRAINT `fk_recurring_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT `chk_recurring_amount_positive`
        CHECK (`amount` > 0),
    CONSTRAINT `chk_recurring_frequency_valid`
        CHECK (`frequency` IN ('daily', 'weekly', 'monthly', 'yearly'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- Table: goals (savings goals & milestone progress)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `goals` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `user_id` INT UNSIGNED NOT NULL,
    `title` VARCHAR(100) NOT NULL,
    `target_amount` DECIMAL(12, 2) NOT NULL,
    `current_amount` DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    `target_date` DATE NOT NULL,
    `icon` VARCHAR(40) NOT NULL DEFAULT 'bi-piggy-bank',
    `color` VARCHAR(20) NOT NULL DEFAULT '#2563eb',
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `idx_goals_user_target` (`user_id`, `target_date`),
    CONSTRAINT `fk_goals_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT `chk_goals_target_positive`
        CHECK (`target_amount` > 0),
    CONSTRAINT `chk_goals_current_nonnegative`
        CHECK (`current_amount` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- Table: audit_logs (security & activity event feed)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `audit_logs` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `user_id` INT UNSIGNED NOT NULL,
    `action` VARCHAR(60) NOT NULL,
    `details` VARCHAR(255) NOT NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `idx_audit_user_created` (`user_id`, `created_at`),
    CONSTRAINT `fk_audit_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- Table: subscriptions (v3.0)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `subscriptions` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `user_id` INT UNSIGNED NOT NULL,
    `name` VARCHAR(100) NOT NULL,
    `category` VARCHAR(50) NOT NULL DEFAULT 'Bills and Taxes',
    `price` DECIMAL(12, 2) NOT NULL,
    `billing_cycle` VARCHAR(20) NOT NULL DEFAULT 'monthly',
    `renewal_date` DATE NOT NULL,
    `status` VARCHAR(20) NOT NULL DEFAULT 'active',
    `notes` VARCHAR(255) NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `idx_subscriptions_user_renewal` (`user_id`, `status`, `renewal_date`),
    CONSTRAINT `fk_subscriptions_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT `chk_subscriptions_price_positive`
        CHECK (`price` > 0),
    CONSTRAINT `chk_subscriptions_cycle_valid`
        CHECK (`billing_cycle` IN ('weekly', 'monthly', 'quarterly', 'yearly')),
    CONSTRAINT `chk_subscriptions_status_valid`
        CHECK (`status` IN ('active', 'cancelled'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- Table: notifications (v3.0)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `notifications` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `user_id` INT UNSIGNED NOT NULL,
    `notif_type` VARCHAR(40) NOT NULL,
    `title` VARCHAR(120) NOT NULL,
    `message` VARCHAR(255) NOT NULL,
    `severity` VARCHAR(20) NOT NULL DEFAULT 'info',
    `dedup_key` VARCHAR(120) NULL,
    `is_read` TINYINT(1) NOT NULL DEFAULT 0,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `idx_notifications_user_read` (`user_id`, `is_read`, `created_at`),
    UNIQUE KEY `uq_notifications_user_dedup` (`user_id`, `dedup_key`),
    CONSTRAINT `fk_notifications_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- Table: user_settings (v3.0)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `user_settings` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `user_id` INT UNSIGNED NOT NULL,
    `currency_symbol` VARCHAR(8) NOT NULL DEFAULT '₹',
    `theme` VARCHAR(16) NOT NULL DEFAULT 'light',
    `notify_budget` TINYINT(1) NOT NULL DEFAULT 1,
    `notify_recurring` TINYINT(1) NOT NULL DEFAULT 1,
    `notify_subscriptions` TINYINT(1) NOT NULL DEFAULT 1,
    `notify_goals` TINYINT(1) NOT NULL DEFAULT 1,
    `notify_summary` TINYINT(1) NOT NULL DEFAULT 1,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_user_settings_user` (`user_id`),
    CONSTRAINT `fk_user_settings_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- Shared Expense Groups (v3.0)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `expense_groups` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `name` VARCHAR(100) NOT NULL,
    `description` VARCHAR(255) NULL,
    `created_by` INT UNSIGNED NOT NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    CONSTRAINT `fk_expense_groups_creator`
        FOREIGN KEY (`created_by`) REFERENCES `users` (`id`)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `group_members` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `group_id` INT UNSIGNED NOT NULL,
    `user_id` INT UNSIGNED NULL,
    `display_name` VARCHAR(80) NOT NULL,
    `email` VARCHAR(120) NULL,
    `added_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `idx_group_members_group` (`group_id`),
    KEY `idx_group_members_user` (`user_id`),
    CONSTRAINT `fk_group_members_group`
        FOREIGN KEY (`group_id`) REFERENCES `expense_groups` (`id`)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT `fk_group_members_user`
        FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `group_expenses` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `group_id` INT UNSIGNED NOT NULL,
    `paid_by_member_id` INT UNSIGNED NOT NULL,
    `description` VARCHAR(255) NOT NULL,
    `category` VARCHAR(50) NOT NULL DEFAULT 'Miscellaneous',
    `amount` DECIMAL(12, 2) NOT NULL,
    `split_type` VARCHAR(20) NOT NULL DEFAULT 'equal',
    `expense_date` DATE NOT NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `idx_group_expenses_group_date` (`group_id`, `expense_date`),
    CONSTRAINT `fk_group_expenses_group`
        FOREIGN KEY (`group_id`) REFERENCES `expense_groups` (`id`)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT `fk_group_expenses_payer`
        FOREIGN KEY (`paid_by_member_id`) REFERENCES `group_members` (`id`)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT `chk_group_expenses_amount_positive`
        CHECK (`amount` > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `group_splits` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `group_expense_id` INT UNSIGNED NOT NULL,
    `member_id` INT UNSIGNED NOT NULL,
    `share_amount` DECIMAL(12, 2) NOT NULL,
    PRIMARY KEY (`id`),
    KEY `idx_group_splits_expense` (`group_expense_id`),
    CONSTRAINT `fk_group_splits_expense`
        FOREIGN KEY (`group_expense_id`) REFERENCES `group_expenses` (`id`)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT `fk_group_splits_member`
        FOREIGN KEY (`member_id`) REFERENCES `group_members` (`id`)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `group_settlements` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `group_id` INT UNSIGNED NOT NULL,
    `from_member_id` INT UNSIGNED NOT NULL,
    `to_member_id` INT UNSIGNED NOT NULL,
    `amount` DECIMAL(12, 2) NOT NULL,
    `settled_date` DATE NOT NULL,
    `note` VARCHAR(255) NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `idx_group_settlements_group` (`group_id`),
    CONSTRAINT `fk_group_settlements_group`
        FOREIGN KEY (`group_id`) REFERENCES `expense_groups` (`id`)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT `fk_group_settlements_from`
        FOREIGN KEY (`from_member_id`) REFERENCES `group_members` (`id`)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT `fk_group_settlements_to`
        FOREIGN KEY (`to_member_id`) REFERENCES `group_members` (`id`)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT `chk_group_settlements_amount_positive`
        CHECK (`amount` > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
