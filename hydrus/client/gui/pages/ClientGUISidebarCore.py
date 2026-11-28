import collections.abc

from qtpy import QtCore as QC
from qtpy import QtWidgets as QW

from hydrus.core import HydrusLists

from hydrus.client import ClientConstants as CC
from hydrus.client import ClientGlobals as CG
from hydrus.client import ClientLocation
from hydrus.client.gui import QtPorting as QP
from hydrus.client.gui.lists import ClientGUIListBoxes
from hydrus.client.gui.pages import ClientGUIPageManager
from hydrus.client.gui.pages import ClientGUIMediaResultsPanel
from hydrus.client.gui.pages import ClientGUIMediaResultsPanelThumbnails
from hydrus.client.gui.pages import ClientGUIMediaResultsPanelSortCollect
from hydrus.client.gui.search import ClientGUIACDropdown
from hydrus.client.media import ClientMediaCollect
from hydrus.client.media import ClientMediaResult
from hydrus.client.metadata import ClientTags
from hydrus.client.search import ClientSearchPredicate
from hydrus.client.search import ClientSearchTagContext

class ListBoxTagsMediaSidebar( ClientGUIListBoxes.ListBoxTagsMedia ):
    
    predicatesEntered = QC.Signal( ClientGUIACDropdown.PredicatesBroadcast )
    
    def __init__( self, parent: QW.QWidget, page_manager: ClientGUIPageManager.PageManager, page_key, tag_display_type = ClientTags.TAG_DISPLAY_SELECTION_LIST, tag_autocomplete: ClientGUIACDropdown.AutoCompleteDropdownTagsRead | None = None ):
        
        super().__init__( parent, tag_display_type, CC.TAG_PRESENTATION_SEARCH_PAGE, include_counts = True )
        
        self._page_manager = page_manager
        self._minimum_height_num_chars = 15
        
        self._page_key = page_key
        self._tag_autocomplete = tag_autocomplete
        
        if self._tag_autocomplete is not None:
            
            self.predicatesEntered.connect( self._tag_autocomplete.EnterPredicatesFromSignal )
            
        
    
    def _Activate( self, ctrl_down, shift_down ) -> bool:
        
        predicates = self._GetPredicatesFromTerms( self._selected_terms )
        
        if len( predicates ) > 0:
            
            if ctrl_down:
                
                predicates = [ predicate.GetInverseCopy() for predicate in predicates ]
                
            
            if shift_down and len( predicates ) > 1:
                
                predicates = ( ClientSearchPredicate.Predicate( ClientSearchPredicate.PREDICATE_TYPE_OR_CONTAINER, value = predicates ), )
                
            
            self._EmitPredicates( predicates )
            
            CG.client_controller.pub( 'enter_predicates', self._page_key, predicates )
            
            return True
            
        
        return False
        
    
    def _CanProvideCurrentPagePredicates( self ):
        
        return self._tag_autocomplete is not None
        
    
    def _EmitPredicates( self, predicates: collections.abc.Collection[ ClientSearchPredicate.Predicate ], permit_add: bool = True, permit_remove: bool = True, start_or_predicate: bool = False ):
        
        predicates_broadcast = ClientGUIACDropdown.PredicatesBroadcast(
            list( predicates ),
            permit_add = permit_add,
            permit_remove = permit_remove,
            start_or_predicate = start_or_predicate
        )
        
        self.predicatesEntered.emit( predicates_broadcast )
        
    
    def _GetCurrentLocationContext( self ):
        
        return self._page_manager.GetLocationContext()
        
    
    def _GetCurrentPagePredicates( self ) -> set[ ClientSearchPredicate.Predicate ]:
        
        if self._tag_autocomplete is None:
            
            return set()
            
        else:
            
            return set( self._tag_autocomplete.GetPredicates() )
            
        
    
    def _ProcessMenuPredicateEvent( self, command ):
        
        ( predicates, or_predicate, inverse_predicates, namespace_predicate, inverse_namespace_predicate ) = self._GetSelectedPredicatesAndInverseCopies()
        
        default_predicates_to_emit = None
        permit_remove = True
        permit_add = True
        
        if command == 'add_predicates':
            
            default_predicates_to_emit = predicates
            permit_remove = False
            
        elif command == 'add_or_predicate':
            
            if or_predicate is None:
                
                return
                
            
            default_predicates_to_emit = ( or_predicate, )
            permit_remove = False
            
        elif command == 'dissolve_or_predicate':
            
            or_preds = [ p for p in predicates if p.IsORPredicate() ]
            
            sub_preds = HydrusLists.MassUnion( [ p.GetValue() for p in or_preds ] )
            
            self._EmitPredicates( or_preds, permit_add = False, permit_remove = True )
            self._EmitPredicates( sub_preds, permit_add = True, permit_remove = False )
            
            CG.client_controller.pub( 'enter_predicates', self._page_key, or_preds, permit_remove = True, permit_add = False )
            CG.client_controller.pub( 'enter_predicates', self._page_key, sub_preds, permit_remove = False, permit_add = True )
            
        elif command == 'replace_or_predicate':
            
            if or_predicate is None:
                
                return
                
            
            self._EmitPredicates( predicates, permit_add = False, permit_remove = True )
            self._EmitPredicates( ( or_predicate, ), permit_add = True, permit_remove = False )
            
            CG.client_controller.pub( 'enter_predicates', self._page_key, predicates, permit_remove = True, permit_add = False )
            CG.client_controller.pub( 'enter_predicates', self._page_key, ( or_predicate, ), permit_remove = False, permit_add = True )
            
        elif command == 'start_or_predicate':
            
            self._EmitPredicates( predicates, start_or_predicate = True )
            
            CG.client_controller.pub( 'enter_predicates', self._page_key, predicates, start_or_predicate = True )
            
        elif command == 'remove_predicates':
            
            default_predicates_to_emit = predicates
            permit_add = False
            
        elif command == 'add_inverse_predicates':
            
            default_predicates_to_emit = inverse_predicates
            permit_remove = False
            
        elif command == 'add_namespace_predicate':
            
            default_predicates_to_emit = ( namespace_predicate, )
            permit_remove = False
            
        elif command == 'add_inverse_namespace_predicate':
            
            default_predicates_to_emit = ( inverse_namespace_predicate, )
            permit_remove = False
            
        
        if default_predicates_to_emit is not None:
            
            self._EmitPredicates( default_predicates_to_emit, permit_add = permit_add, permit_remove = permit_remove )
            
            CG.client_controller.pub( 'enter_predicates', self._page_key, default_predicates_to_emit, permit_remove = permit_remove, permit_add = permit_add )
            
        
    
    def SetTagsByMediaResultsFromMediaResultsPanel( self, media_results: collections.abc.Collection[ ClientMediaResult.MediaResult ], tags_changed, capped_due_to_setting ):
        """
        Override to fetch global tag counts from the database instead of local counts from selected media.
        This shows the total number of files with each tag across all imported files.
        """
        self.cappedDueToSetting.emit( capped_due_to_setting )
        
        if not isinstance( media_results, set ):
            media_results = set( media_results )
        
        # Get tags from the selected media to know which tags to display
        # We still need to know what tags are present in the selection
        local_tags = set()
        for media_result in media_results:
            tags_manager = media_result.GetTagsManager()
            statuses_to_tags = tags_manager.GetStatusesToTags( self._service_key, self._tag_display_type )
            for status_tags in statuses_to_tags.values():
                local_tags.update( status_tags )
        
        if not local_tags:
            # No tags in selection, clear everything
            self._current_tags_to_count.clear()
            self._deleted_tags_to_count.clear()
            self._pending_tags_to_count.clear()
            self._petitioned_tags_to_count.clear()
            self._UpdateTerms()
            self._last_media_results = media_results
            self._DataHasChanged()
            return
        
        # Convert tag strings to tag IDs for database query
        try:
            tag_ids_to_tags = CG.client_controller.db.modules_tags_local_cache.GetTagIdsToTags( tags = local_tags )
            tag_ids = list( tag_ids_to_tags.keys() )
            tags_by_id = { tag_id: tag for tag_id, tag in tag_ids_to_tags.items() }
            
            # Query global counts from database
            # Use combined file service ID and combined tag service ID for "all imported files"
            file_service_id = CG.client_controller.db.modules_services.combined_file_service_id
            tag_service_id = CG.client_controller.db.modules_services.combined_tag_service_id
            
            # Get counts for current and pending tags
            global_counts = CG.client_controller.db.modules_mappings_counts.GetCountsEstimate(
                self._tag_display_type,
                tag_service_id,
                file_service_id,
                tag_ids,
                include_current_tags = True,
                include_pending_tags = True
            )
            
            # Update internal counters with global counts
            self._current_tags_to_count.clear()
            self._deleted_tags_to_count.clear()
            self._pending_tags_to_count.clear()
            self._petitioned_tags_to_count.clear()
            
            for tag_id, count in global_counts.items():
                if tag_id in tags_by_id:
                    tag = tags_by_id[ tag_id ]
                    if count > 0:
                        self._current_tags_to_count[ tag ] = count
            
        except Exception as e:
            # Fallback to original behavior if database query fails
            import traceback
            traceback.print_exc()
            super().SetTagsByMediaResultsFromMediaResultsPanel( media_results, tags_changed, capped_due_to_setting )
            return
        
        self._UpdateTerms()
        self._last_media_results = media_results
        self._DataHasChanged()


class Sidebar( QW.QScrollArea ):

    
    locationChanged = QC.Signal( ClientLocation.LocationContext )
    tagContextChanged = QC.Signal( ClientSearchTagContext.TagContext )
    
    SHOW_COLLECT = True
    
    def __init__( self, parent, page, page_manager: ClientGUIPageManager.PageManager ):
        
        super().__init__( parent )
        
        self.setFrameShape( QW.QFrame.Shape.NoFrame )
        self.setWidget( QW.QWidget( self ) )
        self.setWidgetResizable( True )
        #self.setFrameStyle( QW.QFrame.Shape.Panel | QW.QFrame.Shadow.Sunken )
        #self.setLineWidth( 2 )
        self.setHorizontalScrollBarPolicy( QC.Qt.ScrollBarPolicy.ScrollBarAsNeeded )
        self.setVerticalScrollBarPolicy( QC.Qt.ScrollBarPolicy.ScrollBarAsNeeded )
        
        self._page_manager = page_manager
        
        # page here should be a data object not the UI widget, or an interface, to provide the various 'Get/AppendMediaResults' and such. the future version of MediaList
        self._page = page
        self._page_key = self._page_manager.GetVariable( 'page_key' )
        
        self._page_state = CC.PAGE_STATE_NORMAL
        
        self._current_selection_tags_list = None
        
        self._media_sort_widget = ClientGUIMediaResultsPanelSortCollect.MediaSortControl( self, media_sort = self._page_manager.GetVariable( 'media_sort' ) )
        
        if self._page_manager.HasVariable( 'media_collect' ):
            
            media_collect = self._page_manager.GetVariable( 'media_collect' )
            
        else:
            
            media_collect = ClientMediaCollect.MediaCollect()
            
        
        self._media_collect_widget = ClientGUIMediaResultsPanelSortCollect.MediaCollectControl( self, media_collect = media_collect )
        
        if self.SHOW_COLLECT:
            
            self._media_collect_widget.collectChanged.connect( self._CollectChanged )
            
        else:
            
            self._media_collect_widget.hide()
            
        
        self._media_sort_widget.sortChanged.connect( self._SortChanged )
        
    
    def _CollectChanged( self, media_collect ):
        
        self._page_manager.SetVariable( 'media_collect', media_collect )
        
    
    def _GetDefaultEmptyPageStatusOverride( self ) -> str:
        
        return 'empty page'
        
    
    def _MakeCurrentSelectionTagsBox( self, sizer, tag_display_type = None ):
        
        if tag_display_type is None: # petitions sets this guy explicitly and for good reason, so now None
            
            tag_display_type = CG.client_controller.new_options.GetInteger( 'tag_list_tag_display_type_sidebar' )
            
        
        self._current_selection_tags_box = ClientGUIListBoxes.StaticBoxSorterForListBoxTags( self, 'selection tags', CC.TAG_PRESENTATION_SEARCH_PAGE )
        
        self._current_selection_tags_list = ListBoxTagsMediaSidebar( self._current_selection_tags_box, self._page_manager, self._page_key, tag_display_type = tag_display_type )
        
        self._current_selection_tags_box.SetTagsBox( self._current_selection_tags_list )
        
        QP.AddToLayout( sizer, self._current_selection_tags_box, CC.FLAGS_EXPAND_BOTH_WAYS )
        
    
    def _SortChanged( self, media_sort ):
        
        self._page_manager.SetVariable( 'media_sort', media_sort )
        
    
    def ActivateFavouriteSearch( self, fav_search: tuple[ str, str ] ):
        
        pass
        
    
    def ConnectMediaResultsPanelSignals( self, media_panel: ClientGUIMediaResultsPanel.MediaResultsPanel ):
        
        if self._current_selection_tags_list is not None:
            
            media_panel.selectedMediaTagPresentationChanged.connect( self._current_selection_tags_list.SetTagsByMediaFromMediaResultsPanel )
            media_panel.selectedMediaTagPresentationIncremented.connect( self._current_selection_tags_list.IncrementTagsByMedia )
            self._media_collect_widget.collectChanged.connect( media_panel.Collect )
            self._media_sort_widget.sortChanged.connect( media_panel.Sort )
            
            media_panel.PublishSelectionChange()
            
        
    
    def CheckAbleToClose( self, for_session_close = False ):
        
        pass
        
    
    def CleanBeforeClose( self ):
        
        pass
        
    
    def CleanBeforeDestroy( self ):
        
        pass
        
    
    def EnterPredicates( self, predicates: list[ ClientSearchPredicate.Predicate ] ):
        
        pass
        
    
    def GetDefaultEmptyMediaResultsPanel( self, win: QW.QWidget ) -> ClientGUIMediaResultsPanel.MediaResultsPanel:
        
        panel = ClientGUIMediaResultsPanelThumbnails.MediaResultsPanelThumbnails( win, self._page_key, self._page_manager, [] )
        
        status = self._GetDefaultEmptyPageStatusOverride()
        
        panel.SetEmptyPageStatusOverride( status )
        
        return panel
        
    
    def GetMediaCollect( self ):
        
        if self.SHOW_COLLECT:
            
            return self._media_collect_widget.GetValue()
            
        else:
            
            return ClientMediaCollect.MediaCollect()
            
        
    
    def GetMediaSort( self ):
        
        return self._media_sort_widget.GetSort()
        
    
    def GetPageState( self ) -> int:
        
        return self._page_state
        
    
    def PageHidden( self ):
        
        pass
        
    
    def PageShown( self ):
        
        if CG.client_controller.new_options.GetBoolean( 'set_search_focus_on_page_change' ):
            
            self.SetSearchFocus()
            
        
    
    def RefreshQuery( self ):
        
        pass
        
    
    def SetMediaSort( self, media_sort, do_sort = True ):
        
        return self._media_sort_widget.SetSort( media_sort, do_sort = do_sort )
        
    
    def SetSearchFocus( self ):
        
        pass
        
    
    def Start( self ):
        
        pass
        
    
    def REPEATINGPageUpdate( self ):
        
        pass
        
    
