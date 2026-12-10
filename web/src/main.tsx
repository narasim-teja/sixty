import "@fontsource/chakra-petch/latin-400.css";
import "@fontsource/chakra-petch/latin-500.css";
import "@fontsource/chakra-petch/latin-600.css";
import "@fontsource/chakra-petch/latin-700.css";
import "@fontsource/chakra-petch/latin-700-italic.css";
import "@fontsource-variable/martian-mono/index.css";
import "./ui/theme.css";
import { render } from "preact";
import { App } from "./app/App.tsx";

render(<App />, document.getElementById("app")!);
