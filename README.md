# Inkling books

The books that parents can get over WiFi in the Inkling app (parent corner, **Get books**).

## Add a book

1. Open the [books folder upload page](https://github.com/sahilm2189/inkling-books/upload/main/books).
2. Drag in the `.storypack` files: the story, and its activities and coloring pages if it has any.
3. Press **Commit changes**.

After a minute or two the [Actions page](https://github.com/sahilm2189/inkling-books/actions) shows a green check, and within about 5 minutes the book is in the app. A red cross means a file has a problem. Open it to read what to fix; the app keeps showing the books it had.

- **Change a book:** upload a file with the same name. Tablets that have the book show an Update button.
- **Remove a book:** delete its files from `books`. Tablets that already have it keep it.
- **Show prices:** add `prices.csv` to `books` with the columns `book,rent,buy`, for example `luna-finds-a-friend,$1,$4`. Prices are only shown. Nothing is charged.

This repository is public, so anyone can copy these books. Only add books that are fine to give away.

Do not edit the `shelf` folder. It is rebuilt each time.
