-- =============================================================================
-- Migration 001: v3.0 Expansion
-- Adds: subscriptions, notifications, user_settings, shared expense groups
--       (expense_groups, group_members, group_expenses, group_splits,
--        group_settlements), and recurring_expenses kind/duplicate guard.
-- =============================================================================

USE `personal_expense_tracker`;

-- Extend recurring_expenses safely for recurring income & duplicate guard (MySQL 8.0 compatible)
SET @col_kind := (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'recurring_expenses' AND COLUMN_NAME = 'kind'
);
SET @sql_kind := IF(@col_kind = 0,
    "ALTER TABLE `recurring_expenses` ADD COLUMN `kind` VARCHAR(20) NOT NULL DEFAULT 'expense'",
    "SELECT 'kind column already exists'"
);
PREPARE stmt_kind FROM @sql_kind;
EXECUTE stmt_kind;
DEALLOCATE PREPARE stmt_kind;

SET @col_lpd := (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'recurring_expenses' AND COLUMN_NAME = 'last_processed_date'
);
SET @sql_lpd := IF(@col_lpd = 0,
    "ALTER TABLE `recurring_expenses` ADD COLUMN `last_processed_date` DATE NULL",
    "SELECT 'last_processed_date column already exists'"
);
PREPARE stmt_lpd FROM @sql_lpd;
EXECUTE stmt_lpd;
DEALLOCATE PREPARE stmt_lpd;

-- -----------------------------------------------------------------------------
-- Table: subscriptions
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
-- Table: notifications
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
-- Table: user_settings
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
-- Shared Expense Groups (Split Bills & Settlements)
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
