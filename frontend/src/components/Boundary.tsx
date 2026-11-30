import {Component,type ReactNode} from 'react';
export default class Boundary extends Component<{children:ReactNode;fallback?:ReactNode},{failed:boolean}>{
 state={failed:false};static getDerivedStateFromError(){return{failed:true};}
 render(){return this.state.failed?(this.props.fallback??<div className="empty">Visualization unavailable on this device.<button onClick={()=>this.setState({failed:false})}>Retry visualization</button></div>):this.props.children;}
}
