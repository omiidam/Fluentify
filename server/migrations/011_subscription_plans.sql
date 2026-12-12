-- Subscription plans: the order remembers how many days it buys.
ALTER TABLE purchase_orders ADD COLUMN subscription_days INTEGER NOT NULL DEFAULT 0;
