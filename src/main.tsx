import { render } from 'preact'
import './ui/base.css'
import { RouterOutlet } from './ui/router'

render(<RouterOutlet />, document.getElementById('app')!)
