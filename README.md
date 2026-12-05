<div align="center" markdown="1">

<h1>Commera POS</h1>

**Touch billing at the shop counter, inside Commera**

</div>

Commera POS adds a Point of Sale page to the Commera dashboard. A cashier sells from an iPad, a phone or a desktop, with a barcode scanner or by touch. The sale goes into ERPNext as a Sales Order and a Sales Invoice, so it shows in Commera Orders next to the online orders.

### Features

- Product grid with search, item group tabs and favorites
- Barcode scanner input and camera scan
- Units per item (for example Kg and Bag 5 Kg) with their own prices
- Quantity pad for loose goods, such as 1.5 Kg
- Counter price change, when the POS Profile allows it
- Hold a bill, serve the next customer, then resume it
- Split payment across Cash, UPI and other modes, with change from Cash
- 80 mm receipt with MRP, discount and "You saved"
- Open and close a shift, with expected and counted cash

### Screenshots

**Billing on iPad**: tap or scan items, the bill stays on the right.

![Billing on iPad](docs/ipad-billing-light.webp)

**Phone**: the bill opens as a sheet from the bottom bar.

<img src="docs/phone-cart-dark.webp" alt="Bill sheet on a phone, dark theme" width="260" />

**Receipt**: shown after payment, ready to print.

![Receipt](docs/ipad-receipt-light.webp)

### Installation

You need ERPNext and Commera on Frappe 16 or later. Install Commera first.

```bash
bench get-app https://github.com/Rl0007/commera-pos
bench --site your.site install-app commera_pos
```

The install adds the roles POS Cashier and POS Manager, the order type "POS" on Quotation and Sales Order, and a POS Profile field on Quotation.

### Setup

1. Make a **POS Profile** in ERPNext: company, warehouse, price list, payment modes (one of type Cash) and the users who sell from it. Turn on "Allow User to Edit Rate" if cashiers can change prices.
2. In **ERPNext POS Settings**, set "Invoice Type Created via POS Screen" to "Sales Invoice".
3. In Commera, open **Settings > Point of Sale**. Set the fallback POS Profile, the walk-in customer and the favorites Item Group.
4. Give each cashier the **POS Cashier** role. Give the store manager **POS Manager**.
5. The cashier opens **Point of Sale** in the Commera sidebar and opens a shift.

### How a sale flows

1. A new or held bill is a draft Quotation with order type "POS".
2. At payment, the Quotation is submitted and becomes a Sales Order with order type "POS".
3. A Sales Invoice is made from the order with "Is POS" and "Update Stock" on, with the payments, and submitted. There is no Delivery Note.
4. The order shows in Commera Orders with a Point of Sale card: cashier, counter, shift, invoice and payments.

### Not in version 1

- Returns and refunds
- Credit sales
- Discount codes
- UPI QR on screen
- Offline use
- Barcode label printing
- Item, stock and price list editing (use Commera Products)
- Bill history (use Commera Orders)

Some gaps are in Commera, not in this app. They are listed in [commera-gaps.md](commera_pos/docs/commera-gaps.md).

### Development

```bash
bench --site your.site execute commera_pos.demo.setup_demo
bench --site your.site run-tests --app commera_pos
cd apps/commera_pos && yarn build && cd ../.. && bench build --app commera_pos
```

<p align="center">Built with ♥️ by <a href="https://agrawalrahul.in">Rahul</a></p>
