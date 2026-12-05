self.__MIDDLEWARE_MATCHERS = [
  {
    "regexp": "^\\/honeish-platform(?:\\/(_next\\/data\\/[^/]{1,}))?(?:\\/((?!api|media|admin|_next|renders|fonts|favicon.ico|icon|apple-icon|robots.txt|sitemap.xml|manifest.webmanifest|.*\\..*).*))(\\.json|\\.rsc|\\.segments\\/.+\\.segment\\.rsc)?[\\/#\\?]?$",
    "originalSource": "/((?!api|media|admin|_next|renders|fonts|favicon.ico|icon|apple-icon|robots.txt|sitemap.xml|manifest.webmanifest|.*\\..*).*)"
  }
];self.__MIDDLEWARE_MATCHERS_CB && self.__MIDDLEWARE_MATCHERS_CB()