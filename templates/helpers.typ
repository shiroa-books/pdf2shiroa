#import "@preview/shiroa:0.4.0": is-html-target

#let lean-output(severity, body) = {
  let colors = (
    info: (bg: rgb("#f3f6fa"), stroke: rgb("#4a7ab5"), label: "Output"),
    warning: (bg: rgb("#fff8e6"), stroke: rgb("#d99b26"), label: "Warning"),
    error: (bg: rgb("#fdf2f2"), stroke: rgb("#c94a4a"), label: "Error"),
  )
  let style = colors.at(severity, default: colors.info)
  if is-html-target() {
    html.elem("div", attrs: (class: "lean-output lean-output-" + severity))[
      #html.elem("div", attrs: (class: "lean-output-title"), style.label)
      #html.elem("div", attrs: (class: "lean-output-body"), body)
    ]
  } else {
    block(
      width: 100%,
      inset: 8pt,
      radius: 4pt,
      fill: style.bg,
      stroke: (left: 3pt + style.stroke),
    )[
      #text(size: 8.5pt, weight: "bold", fill: style.stroke)[#style.label]
      #parbreak()
      #body
    ]
  }
}

#let example-file(filename, body) = {
  if is-html-target() {
    html.elem("div", attrs: (class: "example-file"))[
      #html.elem("div", attrs: (class: "example-file-name"))[File: #raw(filename)]
      #body
    ]
  } else {
    block(width: 100%)[
      #text(size: 8.5pt, style: "italic", fill: luma(90))[File: `#filename`]
      #body
    ]
  }
}

#let callout(title: none, body) = {
  if is-html-target() {
    html.elem("div", attrs: (class: "callout"))[
      #if title != none [
        #html.elem("div", attrs: (class: "callout-title"), title)
      ]
      #html.elem("div", attrs: (class: "callout-body"), body)
    ]
  } else {
    block(
      width: 100%,
      inset: 10pt,
      radius: 4pt,
      fill: luma(246),
      stroke: (left: 3pt + luma(160)),
    )[
      #if title != none [
        #text(weight: "bold")[#title]
        #parbreak()
      ]
      #body
    ]
  }
}
