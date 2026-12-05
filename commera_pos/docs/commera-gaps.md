# Commera gaps for the POS

Things Commera does not do for a POS sale yet. Commera is not changed for the POS (decision 10), so each gap stays open until Commera supports it.

## Discount codes cannot be used at the counter

`save_bill` refuses a `coupon_code`, and a bill always returns `coupon_code: null`.

- Commera applies code discounts only to a storefront cart. `is_storefront_cart` needs `order_type == "Shopping Cart"` (`apps/commera/commera/discounts/pricing.py:25`), and `is_repriced` uses it (`pricing.py:29-31`).
- For a POS Quotation, `apply_code_discounts` (`pricing.py:88-91`) only replays allocations that are already recorded. It never reads `custom_discount_codes`, so a code on the quotation gives no discount.
- The SDK entry point `add_discount_code` (`apps/commera/commera/sdk/cart.py:194-197`) works on the shopper's session Commera Cart (`get_existing_cart`, `cart.py:218`), not on a quotation chosen by name.
- The only other way in is `doc.flags.commera_discounts` (`apps/commera/commera/discounts/selection.py:108-110`). It takes discounts without their codes, so code checks and per-code use counts would be skipped. The POS does not use it.

To support codes, Commera must reprice a Quotation with `order_type == "POS"`, or give the SDK a call that applies codes to a named quotation.

## POS sales are not in Commera analytics

`apps/commera/commera/api/admin/orders.py:986` counts only "Shopping Cart" orders (already accepted in decision 10).

## Commera hooks checked on POS documents

The hooks in `apps/commera/commera/hooks.py:325-532` for Quotation, Sales Order and Sales Invoice run on POS documents. They do no harm:

- The discount hooks do nothing, because a POS document has no code allocations.
- `update_so_status_from_related_doc` queues the ecommerce status job. That job fires storefront events only for "Shopping Cart" orders (`apps/commera/commera/utils.py:1053`), and `invoice_cod_order` returns early for other order types (`apps/commera/commera/api/payments.py:1234-1242`).
- `refuse_cart_quotation_invoice` blocks only "Shopping Cart" quotations.

`test_pay_completes_order_moves_stock_and_gives_change` checks that paying a bill adds no Email Queue rows.

## Plugin breadcrumbs outlive their page

`clear()` in `apps/commera/dashboard/src/components/PluginPageFrame.vue:24` is never called, so breadcrumbs set by `pos/<bill>` stay in the header after the route goes back to `pos`. The new-bill page sets empty breadcrumbs itself.

## Commera Orders shows POS orders as cash on delivery and shipped

A paid POS sale opens in Commera Orders with a "Cash on delivery" payment badge and a timeline that goes to Shipped.

- Commera sets `custom_ecommerce_payment_mode` to COD on every Sales Order, and `describe_payment_state` shows "Cash on delivery" for it (`apps/commera/commera/api/admin/orders.py:326-327`).
- The order timeline (`apps/commera/dashboard/src/components/OrderProgress.vue:16`) has shipping steps that a counter sale never goes through.

Commera must read `order_type == "POS"` and show the sale as paid at the counter, without shipping steps.

## Plugin page-header actions cannot be sized

`usePage().setActions()` takes only label, icon, variant, loading, disabled and onClick (`apps/commera/dashboard/src/components/PluginPageFrame.vue:49-58`). Commera draws the buttons at its own size, so the "Close shift" action cannot follow the POS touch sizes (44px and more on touch screens).

## Commera analytics ignores order_type POS

The sales filter in `apps/commera/commera/api/admin/orders.py:986` keeps only `order_type == "Shopping Cart"`, so POS sales are missing from Commera analytics and the home overview.

## The POS page height is tied to Commera's page padding

On tablets and desktops the plugin page sits inside Commera's `PageBody`, which pads the bottom with `pb-32` (`apps/commera/dashboard/src/components/PageBody.vue:14`, used by `PluginPageFrame.vue:99`). The billing screen cancels it with `sm:-mb-32 sm:h-[calc(100dvh-5.5rem)]` (`commera/components/BillingScreen.vue`), where 5.5rem is Commera's header plus top padding. A change to either size in Commera breaks the POS height. `fullscreen` for tablets, or a "fill" page width option, would remove this.

The cart sheet body is capped with `SHEET_BODY_MAX` (`commera/shared/sizes.js`), which allows for frappe-ui BottomSheet's drag handle (1.75rem).

## Toasts cover the POS Pay bar

Commera mounts one bottom toaster for the whole dashboard, so error toasts sit over the phone Pay bar and sheet buttons. The plugin lifts it while the POS is open: `commera/shared/toastPlacement.js` adds classes to `[data-sonner-toaster]` and sets the bottom offset above every `[data-toast-above]` element. Commera could take a per-page toast offset instead.
