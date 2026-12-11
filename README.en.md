<img src="static/yolab-logo.png" alt="YoLab" width="64">

# YoLab Document Entry

When an invoice arrives as a PDF or photo, the printed total can look plausible even when a line is wrong. YoLab extracts the header and line items, checks them against the item list and the arithmetic, and shows the source beside each field. Reviewers can correct a value or document an exception before exporting to Excel or an ERP-ready CSV.

## Review a document

**Find a discrepancy.** In the sample invoice, 7 × $83.14 comes to $581.98. The printed line says $593.98. Select the red amount to locate it on the original and see the $12.00 difference.

![Invoice review with the original amount highlighted and the discrepancy explained](docs/screenshots/en-review.png)

**Track open work.** Open a purchase order, delivery note or invoice. Confirmed documents have Excel and CSV download links.

![Sample documents, pending reviews and a confirmed purchase order with export links](docs/screenshots/en-list.png)

**Check a Tax ID against the photo.** Select the Tax ID field to highlight its source. Compare each character in `DEMO-2799` with the photo, paying particular attention to the letter O and the digit 0.

![Tax ID field beside the highlighted source on a simulated invoice photo](docs/screenshots/en-photo-edit.png)

## Offline results on fictional documents

The fixed English test set contains 36 fictional documents across six layouts. Each original was rendered as a text PDF and a simulated photo. A program compared the extracted fields and row order with JSON ground truth using seed 5150.

| Input | Every field copied correctly | Deliberate errors flagged red | Incorrect fields marked green |
| --- | ---: | ---: | ---: |
| Text PDF | 36/36 | 15/15 | 0 |
| Simulated photo | 31/36 | 15/15 | 0 |

An exact transcription preserves a mistake printed on the original. A separate check measures whether the app flags it. The five photo transcription errors involved three Tax IDs and two quantities. [Field accuracy and processing times](docs/metrics-en.md)

## What can be customized

- Document labels, page layouts and line-item columns for your suppliers.
- Customer, supplier and item lists, date rules and sales tax. The English demo uses USD and a configurable 8% rate. [English master data](config/master.en.toml)
- Excel headings and ERP CSV column order, names, date format and encoding. [Export settings](config/export.toml)

## Limitations

The benchmark covers generated layouts and simulated camera effects. Real supplier documents, phone photos and imports into a specific ERP need separate validation. Offline PDFs require a text layer. Uploads support PDF, JPG and PNG up to 10 MiB per file and five pages per PDF.

Tax ID is optional. The app asks reviewers to check IDs read from photos and applies no checksum. Records and previews stay in server memory until restart. Optional Claude mode sends documents to the Anthropic API and lacks source boxes. The English integration was tested with simulated responses only.

## Run the demo

With Python 3.12 installed, run this command from the repository root. The first setup needs internet access to install dependencies.

```sh
python scripts/demo.py
```

Open [the English demo](http://127.0.0.1:8767/?lang=en) when the server is ready. Offline mode needs no credentials. Choose **Invoice**, press **Tab** to move between flags and **Enter** to accept a yellow field. To retain a red value, add a note and select **Keep with note**. Once all flags are resolved, select **Confirm document** to enable downloads. Press Enter in the terminal to stop the server.

## Technology and license

Python, FastAPI, plain HTML/CSS/JavaScript, pdfplumber, RapidOCR, ReportLab, Pillow, openpyxl and the optional Anthropic SDK. The code uses the [MIT license](LICENSE). The demo fonts are covered by the [SIL Open Font License](assets/OFL.txt) and the [Bitstream Vera license](assets/bitstream-vera-license.txt).

The test suite and both offline benchmarks passed on Windows and Ubuntu for commit `97a1615`. [View the GitHub Actions run](https://github.com/Yakitori197/yolab-doc-entry/actions/runs/48714761325)
