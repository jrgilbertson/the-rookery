- `repo-captain` records a verdict card as open only after every attachment
  finished uploading and a `loop.answer` read of the card shows it open with
  its picture. Before, a card whose screenshot upload had not landed was
  recorded as open while the operator could not see it, and it stayed
  invisible across wakes until a replacement was posted. A failed upload or
  read now takes the failed-post path: the Captain withdraws any card the
  post returned and asks in its chat.
- UI verdict cards attach one image that shows the 1280 px and 390 px
  screenshots side by side, as the card's `shot`, within Loop's limit of
  2560 x 1600 px and 1.5 MB. Loop rejects a card that carries a second
  attachment it does not show.
