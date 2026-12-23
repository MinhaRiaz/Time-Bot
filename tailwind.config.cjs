// Design tokens from the supplied Stitch export.
const colors = {
  primary: "#365641", "on-primary": "#FFFFFF",
  "primary-container": "#D5FADE", "on-primary-container": "#183624",
  "primary-soft": "#EBF5ED",
  secondary: "#40627D", "on-secondary": "#FFFFFF",
  "secondary-container": "#E7F2FF", "on-secondary-container": "#0C334D",
  tertiary: "#564774", "on-tertiary": "#FFFFFF",
  "tertiary-container": "#F7EDFF", "on-tertiary-container": "#21133D",
  success: "#2E6F40", "on-success": "#FFFFFF",
  "success-container": "#DDF3E4", "on-success-container": "#133A1E",
  warning: "#8A5A00", "on-warning": "#FFFFFF",
  "warning-container": "#FFF0D6", "on-warning-container": "#422A00",
  error: "#BA1A1A", "on-error": "#FFFFFF",
  "error-container": "#FFDAD6", "on-error-container": "#410002",
  background: "#F9FAF3", "on-background": "#1A1C19",
  surface: "#F9FAF3", "surface-container-lowest": "#FFFFFF",
  "surface-container-low": "#F3F4EE", "surface-container": "#EEEEE8",
  "surface-container-high": "#E8E9E2", "surface-container-highest": "#E2E3DD",
  "on-surface": "#1A1C19", "on-surface-variant": "#5D5F5A",
  outline: "#727972", "outline-variant": "#DEE4DC",
  "inverse-surface": "#2F312D", "inverse-on-surface": "#F0F1EB"
};

module.exports = {
  content: ["./app/templates/**/*.html", "./app/static/js/**/*.js"],
  theme: {
    extend: {
      colors,
      borderRadius: { sm: "8px", DEFAULT: "12px", md: "12px", lg: "16px", xl: "20px", "2xl": "24px", full: "9999px" },
      spacing: { "gutter-xs": "4px", "gutter-sm": "8px", "gutter-md": "16px", "gutter-lg": "24px", "gutter-xl": "32px", section: "28px", "page-margin": "20px", "nav-height": "72px" },
      fontFamily: { display: ["Instrument Sans", "sans-serif"], headline: ["Instrument Sans", "sans-serif"], title: ["Instrument Sans", "sans-serif"], body: ["Poppins", "sans-serif"], label: ["Poppins", "sans-serif"], mono: ["Source Code Pro", "monospace"] },
      fontSize: {
        "display-lg": ["36px", { lineHeight: "44px", letterSpacing: "-0.5px", fontWeight: "700" }],
        "display-lg-mobile": ["28px", { lineHeight: "34px", letterSpacing: "-0.25px", fontWeight: "700" }],
        "headline-lg": ["24px", { lineHeight: "30px", fontWeight: "600" }],
        "headline-md": ["20px", { lineHeight: "26px", fontWeight: "600" }],
        "title-lg": ["18px", { lineHeight: "24px", fontWeight: "600" }],
        "title-md": ["16px", { lineHeight: "22px", fontWeight: "600" }],
        "body-lg": ["15px", { lineHeight: "22px" }],
        "body-md": ["14px", { lineHeight: "20px" }],
        "body-sm": ["12px", { lineHeight: "16px" }],
        "label-lg": ["14px", { lineHeight: "20px", fontWeight: "500" }],
        "label-md": ["12px", { lineHeight: "16px", fontWeight: "500" }],
        "label-sm": ["12px", { lineHeight: "14px", fontWeight: "500" }],
        "mono-md": ["13px", { lineHeight: "18px", fontWeight: "500" }],
        "mono-sm": ["12px", { lineHeight: "14px", fontWeight: "500" }]
      },
      transitionDuration: { "state-change": "120ms", "surface-enter": "240ms", "surface-exit": "160ms" }
    }
  }
};
